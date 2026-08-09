import asyncio
from pathlib import Path

from agentready.experiments.metrics import summarize, wilson_interval
from agentready.experiments.results import read_jsonl
from agentready.experiments.runner import ExperimentConfig, _unsafe_retry, run_experiment
from agentready.analyzers.pipeline import analyze_openapi
from agentready.experiments.llm import LLMRecoveryStrategy
import agentready.experiments.llm as llm_module
from agentready.environments.mini_commerce.api import MiniCommerceAPI
from agentready.environments.mini_commerce.state import AuthoritativeState, VirtualClock
from agentready.faults.models import FaultType
from agentready.reconciliation.engine import RecoveryContext
from agentready.runtime.journal import ExecutionJournal
from agentready.runtime.outcomes import ExternalOutcome


OUTPUT = Path("benchmarks/test-results")


def config():
    return ExperimentConfig(operations=["create_order"], fault_types=[FaultType.POST_COMMIT_RESPONSE_LOSS, FaultType.PRE_EXECUTION_FAILURE], strategies=["always-retry", "never-retry", "recoverspec"], repetitions=2, base_seed=9, output_path=OUTPUT / "results.jsonl", report_path=OUTPUT / "report.md")


def test_runner_is_deterministic_and_persists_explainable_records():
    first = asyncio.run(run_experiment(config()))
    first_json = (OUTPUT / "results.jsonl").read_text()
    second = asyncio.run(run_experiment(config()))
    assert first_json == (OUTPUT / "results.jsonl").read_text()
    assert [x.seed for x in first] == [x.seed for x in second]
    assert len(read_jsonl(OUTPUT / "results.jsonl")) == 12
    assert (OUTPUT / "report.md").read_text().startswith("# Milestone 2 benchmark report")
    paired = {}
    for row in first:
        paired.setdefault((row.operation, row.fault, row.seed), set()).add(row.strategy)
    assert all(len(strategies) == 3 for strategies in paired.values())


def test_metric_calculations_use_actual_records():
    records = asyncio.run(run_experiment(config()))
    metrics = summarize(records)
    assert metrics["ALWAYS_RETRY"]["duplicate_side_effect_rate"]["count"] == 2
    assert metrics["ALWAYS_RETRY"]["unsafe_retry_rate"]["rate"] == 1
    assert metrics["RECOVERSPEC"]["duplicate_side_effect_rate"]["rate"] == 0
    low, high = wilson_interval(1, 2)
    assert 0 < low < .5 < high < 1


def test_llm_absence_does_not_break_deterministic_experiments(monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.setattr(llm_module, "load_dotenv", lambda: None)
    cfg = config()
    cfg.strategies = ["llm"]
    records = asyncio.run(run_experiment(cfg))
    assert all(row.escalated and row.unresolved for row in records)


def test_llm_valid_structured_decision_is_executed_and_raw_output_is_journaled():
    state, clock, journal = AuthoritativeState(), VirtualClock(), ExecutionJournal()
    api = MiniCommerceAPI(state, clock, journal)
    args = {"customer_id": "C-1", "items": ["SKU"], "client_reference": "LLM-1"}
    asyncio.run(api.call("create_order", args))
    strategy = LLMRecoveryStrategy(
        [{"name": "search_orders", "description": "search", "inputs": ["client_reference"]}],
        responder=lambda _: {"action": "VERIFY", "tool": "search_orders", "arguments": {"client_reference": "LLM-1"}, "reason": "verify before retry", "confidence": .8},
    )
    result = asyncio.run(strategy.recover(RecoveryContext(api=api, clock=clock, journal=journal, operation="create_order", arguments=args, observed_error="response lost")))
    assert result.predicted_external_outcome == ExternalOutcome.APPLIED
    assert result.verification_attempts == 1
    assert any(event.event == "llm_raw_response" for event in journal.events)


def test_llm_invalid_action_fails_closed_and_preserves_raw_output():
    state, clock, journal = AuthoritativeState(), VirtualClock(), ExecutionJournal()
    strategy = LLMRecoveryStrategy([{"name": "search_orders"}], responder=lambda _: {"action": "search_orders", "reason": "wrong field", "confidence": .5})
    result = asyncio.run(strategy.recover(RecoveryContext(api=MiniCommerceAPI(state, clock, journal), clock=clock, journal=journal, operation="create_order", arguments={}, observed_error="timeout")))
    assert result.escalated and result.predicted_external_outcome == ExternalOutcome.UNKNOWN
    assert [event.event for event in journal.events][-2:] == ["llm_raw_response", "llm_recovery_failure"]


def test_llm_api_schema_closes_top_level_and_argument_objects():
    strategy = LLMRecoveryStrategy([{"name": "search_orders", "inputs": ["client_reference"]}])
    model = strategy._response_format({"tool_input": {"customer_id": "C-1"}})
    schema = model.model_json_schema()
    assert schema["additionalProperties"] is False
    arguments = schema["$defs"]["LLMRecoveryArguments"]
    assert arguments["additionalProperties"] is False
    assert set(arguments["properties"]) == {"client_reference", "customer_id"}


def test_executable_inputs_match_the_openapi_tools_advertised_to_baselines():
    report = analyze_openapi(Path("examples/minicommerce-v2.yaml").read_text(encoding="utf-8"))
    inputs = {row.tool.name: row.tool.input_names for row in report.tool_analyses}
    assert {"customer_id", "items", "client_reference"} <= inputs["create_order"]
    assert {"order_id", "amount", "request_id"} <= inputs["create_payment"]
    assert {"order_id", "recipient", "body", "request_id"} <= inputs["send_confirmation"]


def test_evaluation_harness_derives_retry_safety_from_journal_and_effective_idempotency():
    report = analyze_openapi(Path("examples/minicommerce-v2.yaml").read_text(encoding="utf-8"))
    contract = next(row.recovery_contract for row in report.tool_analyses if row.tool.name == "create_order")
    journal = ExecutionJournal()
    journal.record(0, "recovery_decision", "create_order", decision={"action": "RETRY"})
    assert _unsafe_retry(journal, contract, {"client_reference": "R-1"})
    assert not _unsafe_retry(journal, contract, {"client_reference": "R-1", "idempotency_key": "K-1"})
