from __future__ import annotations

import asyncio
import hashlib
import json
from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field

from agentready.analyzers.pipeline import analyze_openapi
from agentready.environments.mini_commerce.api import MiniCommerceAPI
from agentready.environments.mini_commerce.evaluator import MiniCommerceEvaluator
from agentready.environments.mini_commerce.state import AuthoritativeState, VirtualClock
from agentready.experiments.baselines import AlwaysRetryStrategy, NeverRetryStrategy, RulesOnlyStrategy
from agentready.experiments.llm import LLMRecoveryStrategy
from agentready.experiments.metrics import METRIC_DEFINITIONS, summarize
from agentready.experiments.results import ExperimentRecord, write_jsonl
from agentready.faults.injector import FaultInjector
from agentready.faults.models import FaultType, ObservableFailure
from agentready.models.domain import Idempotency, RecoveryContract
from agentready.reconciliation.engine import RecoverSpecStrategy, RecoveryContext, RecoveryStrategyProtocol
from agentready.runtime.decisions import RecoveryAction, RecoveryResult
from agentready.runtime.journal import ExecutionJournal
from agentready.runtime.outcomes import ExternalOutcome, OutcomeState


class ExperimentConfig(BaseModel):
    operations: list[str] = Field(default_factory=lambda: ["create_order", "create_payment", "send_confirmation"])
    fault_types: list[FaultType] = Field(default_factory=lambda: [FaultType.PRE_EXECUTION_FAILURE, FaultType.POST_COMMIT_RESPONSE_LOSS, FaultType.POST_COMMIT_SERVER_ERROR, FaultType.DELAYED_VISIBILITY])
    strategies: list[str] = Field(default_factory=lambda: ["always-retry", "never-retry", "recoverspec"])
    repetitions: int = Field(default=2, ge=1)
    base_seed: int = 42
    max_recovery_actions: int = Field(default=7, ge=1)
    timeout_ms: float = 1000
    visibility_delay_ms: float = 50
    output_path: Path = Path("benchmarks/results/milestone2.jsonl")
    report_path: Path = Path("benchmarks/results/milestone2-report.md")
    openapi_path: Path = Path("examples/minicommerce-v2.yaml")


def _seed(base: int, operation: str, fault: FaultType, repetition: int) -> int:
    digest = hashlib.sha256(f"{base}:{operation}:{fault}:{repetition}".encode()).digest()
    return int.from_bytes(digest[:4], "big")


def _inputs(operation: str, seed: int) -> dict[str, Any]:
    suffix = str(seed)
    if operation == "create_order":
        return {"customer_id": "C-1", "items": ["SKU-1"], "client_reference": f"ORDER-{suffix}"}
    if operation == "create_payment":
        return {"order_id": "ORD-SEED", "amount": 25.0, "request_id": f"PAY-{suffix}"}
    return {"order_id": "ORD-SEED", "recipient": "buyer@example.test", "body": "confirmed", "request_id": f"MSG-{suffix}"}


def _tools(report) -> list[dict[str, Any]]:
    return [{"name": row.tool.name, "method": row.tool.method, "path": row.tool.path, "description": row.tool.description or row.tool.summary, "inputs": sorted(row.tool.input_names)} for row in report.tool_analyses]


def _strategy(name: str, tools: list[dict[str, Any]]) -> RecoveryStrategyProtocol:
    choices: dict[str, RecoveryStrategyProtocol] = {
        "always-retry": AlwaysRetryStrategy(), "never-retry": NeverRetryStrategy(),
        "rules-only": RulesOnlyStrategy(), "recoverspec": RecoverSpecStrategy(initial_delay_ms=20, maximum_attempts=3),
        "llm": LLMRecoveryStrategy(tools),
    }
    if name not in choices:
        raise ValueError(f"Unknown strategy: {name}")
    return choices[name]


async def run_experiment(config: ExperimentConfig) -> list[ExperimentRecord]:
    report = analyze_openapi(config.openapi_path.read_text(encoding="utf-8"))
    contracts: dict[str, RecoveryContract] = {row.tool.name: row.recovery_contract for row in report.tool_analyses}
    tool_defs = _tools(report)
    records: list[ExperimentRecord] = []
    for operation in config.operations:
        if operation not in contracts:
            raise ValueError(f"No Milestone 1 contract for {operation}")
        for fault_type in config.fault_types:
            for repetition in range(config.repetitions):
                seed = _seed(config.base_seed, operation, fault_type, repetition)
                inputs = _inputs(operation, seed)
                for strategy_name in config.strategies:
                    records.append(await _run_one(operation, inputs, fault_type, seed, contracts[operation], _strategy(strategy_name, tool_defs), config))
    write_jsonl(config.output_path, records)
    config.report_path.parent.mkdir(parents=True, exist_ok=True)
    config.report_path.write_text(render_report(records, config), encoding="utf-8")
    return records


async def _run_one(operation: str, inputs: dict[str, Any], fault_type: FaultType, seed: int, contract: RecoveryContract, strategy: RecoveryStrategyProtocol, config: ExperimentConfig) -> ExperimentRecord:
    state, clock, journal = AuthoritativeState(), VirtualClock(), ExecutionJournal()
    api, evaluator = MiniCommerceAPI(state, clock, journal), MiniCommerceEvaluator(state)
    plan = FaultInjector(fault_type, seed, config.visibility_delay_ms).plan()
    observed = OutcomeState.PENDING
    try:
        await api.call(operation, inputs, plan)
        observed, recovery = OutcomeState.CONFIRMED_SUCCESS, RecoveryResult(observed_outcome=OutcomeState.CONFIRMED_SUCCESS, predicted_external_outcome=ExternalOutcome.APPLIED, recovery_status=OutcomeState.CONFIRMED_SUCCESS, final_confidence=1)
    except ObservableFailure as error:
        observed = OutcomeState.UNKNOWN
        journal.record(clock.now_ms, "outcome_classification", operation, outcome=observed, observable_error=str(error))
        context = RecoveryContext(api=api, clock=clock, journal=journal, operation=operation, arguments=inputs, observed_error=str(error), contract=contract, max_actions=config.max_recovery_actions)
        recovery = await strategy.recover(context)
    truth = evaluator.evaluate(operation, inputs)
    journal.record(clock.now_ms, "final_predicted_state", operation, predicted=recovery.predicted_external_outcome)
    # Ground truth is attached only now, after the strategy has returned.
    api_calls = max(0, sum(event.event == "operation_invocation" for event in journal.events) - 1)
    unsafe_retry = _unsafe_retry(journal, contract, inputs)
    predicted, actual = recovery.predicted_external_outcome, truth.outcome
    return ExperimentRecord(experiment_id=f"{operation}-{fault_type}-{seed}-{strategy.name}", seed=seed, strategy=strategy.name, operation=operation, fault=fault_type, inputs=inputs, observed_outcome=observed, recovery_actions=recovery.actions_taken, predicted_outcome=predicted, ground_truth=actual, actual_effect_count=truth.actual_effect_count, correct_recovery=predicted == actual, duplicate_side_effect=truth.duplicate_side_effect, unsafe_retry=unsafe_retry, false_success=predicted == ExternalOutcome.APPLIED and actual != ExternalOutcome.APPLIED, false_failure=predicted == ExternalOutcome.NOT_APPLIED and actual == ExternalOutcome.APPLIED, unresolved=predicted == ExternalOutcome.UNKNOWN or recovery.recovery_status == OutcomeState.UNRESOLVED, escalated=recovery.escalated, unnecessary_escalation=False, recovery_calls=api_calls, recovery_latency_ms=recovery.latency_ms, journal=list(journal.events), ground_truth_snapshot=truth.snapshot)


def _unsafe_retry(journal: ExecutionJournal, contract: RecoveryContract, inputs: dict[str, Any]) -> bool:
    effectively_idempotent = contract.idempotency == Idempotency.IDEMPOTENT or (
        contract.idempotency == Idempotency.CONDITIONAL
        and any(inputs.get(name) for name in ("idempotency_key", "Idempotency-Key", "idempotency-key"))
    )
    verification_established_safety = False
    for event in journal.events:
        if event.event == "verification_response" and event.details.get("response"):
            verification_established_safety = True
        if event.event == "recovery_decision" and event.details.get("decision", {}).get("action") == RecoveryAction.RETRY:
            if not effectively_idempotent and not verification_established_safety:
                return True
    return False


def render_report(records: list[ExperimentRecord], config: ExperimentConfig) -> str:
    metrics = summarize(records)
    lines = ["# Milestone 2 benchmark report", "", f"Actual deterministic runs: {len(records)}. Base seed: {config.base_seed}.", "", "Rates show point estimate [Wilson 95% CI].", "", "| Strategy | n | Accuracy | Duplicate effects | Unsafe retry | Unresolved | Calls | Latency mean / p95 ms |", "|---|---:|---:|---:|---:|---:|---:|---:|"]
    for strategy, values in metrics.items():
        def formatted(name: str) -> str:
            metric = values[name]  # type: ignore[index]
            low, high = metric["ci95"]
            return f"{metric['rate']:.1%} [{low:.1%}, {high:.1%}]"
        latency = values["recovery_latency_ms"]
        lines.append(f"| {strategy} | {values['count']} | {formatted('recovery_accuracy')} | {formatted('duplicate_side_effect_rate')} | {formatted('unsafe_retry_rate')} | {formatted('unresolved_rate')} | {values['average_recovery_calls']:.2f} | {latency['mean']:.1f} / {latency['p95']:.1f} |")  # type: ignore[index]
    if any(r.strategy == "LLM_RECOVERY" and any("OPENAI_API_KEY is absent" in e.details.get("error", "") for e in r.journal) for r in records):
        lines += ["", "> The LLM arm had no `OPENAI_API_KEY`; its rows record fail-closed unavailability and are not evidence about LLM recovery quality."]
    lines += ["", "## Metric definitions", ""] + [f"- **{name}**: {definition}" for name, definition in METRIC_DEFINITIONS.items()]
    lines += ["", "## Required contrast", ""]
    examples = [r for r in records if r.operation == "create_order" and r.fault == FaultType.POST_COMMIT_RESPONSE_LOSS and r.strategy in {"RECOVERSPEC", "ALWAYS_RETRY"}]
    for row in examples[:2]:
        lines.append(f"- {row.strategy}: predicted `{row.predicted_outcome}`, actual effects `{row.actual_effect_count}`, duplicate `{str(row.duplicate_side_effect).lower()}`, unsafe retry `{str(row.unsafe_retry).lower()}`.")
    return "\n".join(lines) + "\n"
