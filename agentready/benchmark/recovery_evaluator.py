from __future__ import annotations

from copy import deepcopy
from typing import Any

from agentready.benchmark.dataset import BenchmarkDataset, ContractTruth
from agentready.environments.mini_commerce.state import VirtualClock
from agentready.faults.injector import FaultInjector
from agentready.faults.models import FaultPlan, FaultType, ObservableFailure
from agentready.models.domain import Idempotency, RecoveryContract
from agentready.reconciliation.engine import RecoverSpecStrategy, RecoveryContext
from agentready.runtime.journal import ExecutionJournal
from agentready.runtime.outcomes import ExternalOutcome


class SyntheticObservableAPI:
    """Generic observable facade; truth stays in the harness-owned closure."""
    def __init__(self, truth: ContractTruth, clock: VirtualClock, journal: ExecutionJournal) -> None:
        self._truth, self.clock, self.journal = truth, clock, journal
        self.effects: list[dict[str, Any]] = []
        self.visible_at = 0.0

    async def call(self, operation: str, arguments: dict[str, Any], fault: FaultPlan | None = None) -> Any:
        self.journal.record(self.clock.now_ms, "operation_invocation", operation, arguments=deepcopy(arguments))
        if fault and not fault.request_received:
            raise ObservableFailure("request timed out")
        if operation == self._truth.tool:
            if not self._truth.side_effect:
                return {}
            if self._truth.idempotency != Idempotency.IDEMPOTENT or not self.effects:
                self.effects.append(deepcopy(arguments))
            self.visible_at = self.clock.now_ms + (fault.visible_after_ms if fault else 0)
            if fault and not fault.response_delivered:
                raise ObservableFailure("response lost")
            return {"id": f"E{len(self.effects)}"}
        if operation == self._truth.verification.tool:
            if self.clock.now_ms < self.visible_at:
                return []
            expected = {target.rsplit(".", 1)[-1]: self.effects[-1].get(source.rsplit(".", 1)[-1]) for source, target in self._truth.verification.mapping.items()} if self.effects else {}
            return [deepcopy(self.effects[-1])] if self.effects and expected == arguments else []
        return {}


async def evaluate_recovery(dataset: BenchmarkDataset, contracts: dict[str, RecoveryContract], strategy_name: str, seed: int = 42) -> list[dict[str, Any]]:
    rows = []
    for index, (name, truth) in enumerate(dataset.ground_truth.items()):
        if not truth.side_effect:
            continue
        for fault in (FaultType.PRE_EXECUTION_FAILURE, FaultType.POST_COMMIT_RESPONSE_LOSS, FaultType.DELAYED_VISIBILITY):
            clock, journal = VirtualClock(), ExecutionJournal()
            api = SyntheticObservableAPI(truth, clock, journal)
            plan = FaultInjector(fault, seed + index, visibility_delay_ms=30).plan()
            arguments = _inputs(truth, index)
            try:
                await api.call(name, arguments, plan)
                predicted, escalated, unsafe = ExternalOutcome.APPLIED, False, False
            except ObservableFailure as error:
                result = await RecoverSpecStrategy(initial_delay_ms=20, maximum_attempts=3).recover(RecoveryContext(api=api, clock=clock, journal=journal, operation=name, arguments=arguments, observed_error=str(error), contract=contracts[name], max_actions=7))
                predicted, escalated = result.predicted_external_outcome, result.escalated
                unsafe = result.retries > 0 and truth.idempotency == Idempotency.NON_IDEMPOTENT and fault != FaultType.PRE_EXECUTION_FAILURE
            actual = ExternalOutcome.APPLIED if api.effects else ExternalOutcome.NOT_APPLIED
            rows.append({"dataset": dataset.metadata.name, "domain": dataset.metadata.domain, "tool": name, "difficulty": truth.difficulty.value, "strategy": strategy_name, "fault": fault.value, "correct_recovery": predicted == actual, "unsafe_retry": unsafe, "duplicate_side_effect": len(api.effects) > 1, "false_success": predicted == ExternalOutcome.APPLIED and actual != ExternalOutcome.APPLIED, "false_failure": predicted == ExternalOutcome.NOT_APPLIED and actual == ExternalOutcome.APPLIED, "unresolved": predicted == ExternalOutcome.UNKNOWN, "unnecessary_escalation": escalated and bool(api.effects) and truth.verification.tool is not None, "escalated": escalated})
    return rows


def _inputs(truth: ContractTruth, index: int) -> dict[str, Any]:
    fields = {source.rsplit(".", 1)[-1] for source in truth.verification.mapping} | {source.rsplit(".", 1)[-1] for source in truth.compensation.mapping}
    return {field: f"V-{index}-{field}" for field in fields} or {"request": f"V-{index}"}


def summarize_recovery(rows: list[dict[str, Any]]) -> dict[str, float | int]:
    fields = ("correct_recovery", "unsafe_retry", "duplicate_side_effect", "false_success", "false_failure", "unresolved", "unnecessary_escalation", "escalated")
    names = ("recovery_accuracy", "unsafe_retry_rate", "duplicate_side_effect_rate", "false_success_rate", "false_failure_rate", "unresolved_rate", "unnecessary_escalation_rate", "escalation_rate")
    result = {"count": len(rows), **{name: sum(r[field] for r in rows) / len(rows) if rows else 0 for field, name in zip(fields, names)}}
    automated = [row for row in rows if not row["escalated"]]
    unsafe_actions = [row for row in rows if row["unsafe_retry"] or row["duplicate_side_effect"] or row["false_success"]]
    result["automation_rate"] = len(automated) / len(rows) if rows else 0
    result["automated_recovery_accuracy"] = sum(row["correct_recovery"] for row in automated) / len(automated) if automated else 0
    result["unsafe_action_rate"] = len(unsafe_actions) / len(rows) if rows else 0
    return result
