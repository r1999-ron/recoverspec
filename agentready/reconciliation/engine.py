from __future__ import annotations

from typing import Any, Protocol

from pydantic import BaseModel, ConfigDict, field_validator

from agentready.environments.mini_commerce.api import ObservableAPI
from agentready.environments.mini_commerce.state import VirtualClock
from agentready.models.domain import Idempotency, RecoveryContract, RecoveryStrategy
from agentready.runtime.decisions import RecoveryAction, RecoveryDecision, RecoveryResult
from agentready.runtime.journal import ExecutionJournal
from agentready.runtime.outcomes import ExternalOutcome, OutcomeState


class RecoveryContext(BaseModel):
    """Only caller-observable capabilities and data cross the recovery boundary."""

    model_config = ConfigDict(arbitrary_types_allowed=True, extra="forbid")
    api: Any
    clock: VirtualClock
    journal: ExecutionJournal
    operation: str
    arguments: dict[str, Any]
    observed_error: str
    contract: RecoveryContract | None = None
    max_actions: int = 5

    @field_validator("api")
    @classmethod
    def observable_api_only(cls, value: Any) -> Any:
        if not callable(getattr(value, "call", None)):
            raise ValueError("recovery API must expose only the observable call capability")
        if hasattr(value, "evaluate") or hasattr(value, "snapshot"):
            raise ValueError("ground-truth capabilities cannot cross the recovery boundary")
        return value


class RecoveryStrategyProtocol(Protocol):
    name: str
    async def recover(self, context: RecoveryContext) -> RecoveryResult: ...


def decision(action: RecoveryAction, attempt: int, reason: str, *, tool: str | None = None, arguments: dict[str, Any] | None = None, confidence: float = .8, evidence: list[str] | None = None) -> RecoveryDecision:
    return RecoveryDecision(action=action, target_tool=tool, arguments=arguments or {}, reason=reason, confidence=confidence, evidence=evidence or [], attempt_number=attempt)


def result(actions: list[RecoveryDecision], predicted: ExternalOutcome, *, confidence: float, latency_ms: float, unsafe_retry: bool = False) -> RecoveryResult:
    escalated = any(x.action == RecoveryAction.ESCALATE for x in actions)
    status = OutcomeState.UNRESOLVED if predicted == ExternalOutcome.UNKNOWN else OutcomeState.CONFIRMED_SUCCESS if predicted == ExternalOutcome.APPLIED else OutcomeState.CONFIRMED_FAILURE
    return RecoveryResult(observed_outcome=OutcomeState.UNKNOWN, predicted_external_outcome=predicted, recovery_status=status, actions_taken=actions, verification_attempts=sum(x.action == RecoveryAction.VERIFY for x in actions), retries=sum(x.action == RecoveryAction.RETRY for x in actions), compensations=sum(x.action == RecoveryAction.COMPENSATE for x in actions), escalated=escalated, latency_ms=latency_ms, final_confidence=confidence, unsafe_retry=unsafe_retry)


class RecoverSpecStrategy:
    name = "RECOVERSPEC"

    def __init__(self, initial_delay_ms: float = 20, maximum_attempts: int = 3, backoff: float = 2) -> None:
        self.initial_delay_ms, self.maximum_attempts, self.backoff = initial_delay_ms, maximum_attempts, backoff

    async def recover(self, context: RecoveryContext) -> RecoveryResult:
        start, actions = context.clock.now_ms, []
        contract = context.contract
        if contract is None:
            actions.append(decision(RecoveryAction.ESCALATE, 1, "No recovery contract is available", confidence=.99))
            return result(actions, ExternalOutcome.UNKNOWN, confidence=.99, latency_ms=context.clock.now_ms - start)
        context.journal.record(context.clock.now_ms, "recovery_contract_selection", context.operation, contract=contract.model_dump(mode="json"))
        if contract.retry_strategy == RecoveryStrategy.SAFE_RETRY:
            d = decision(RecoveryAction.RETRY, 1, "Contract establishes idempotent retry semantics", tool=context.operation, arguments=context.arguments, confidence=contract.confidence, evidence=[e.value for e in contract.evidence])
            actions.append(d); context.journal.record(context.clock.now_ms, "recovery_decision", context.operation, decision=d.model_dump(mode="json"))
            await context.api.call(context.operation, context.arguments)
            return result(actions, ExternalOutcome.APPLIED, confidence=contract.confidence, latency_ms=context.clock.now_ms - start)
        if contract.verification.available and contract.verification.tool:
            verify_args = self._mapped_arguments(contract, context.arguments)
            for attempt in range(1, min(self.maximum_attempts, context.max_actions) + 1):
                if attempt > 1:
                    delay = self.initial_delay_ms * self.backoff ** (attempt - 2)
                    wait = decision(RecoveryAction.WAIT, len(actions) + 1, "Allow eventually consistent verification state to become visible", arguments={"delay_ms": delay}, confidence=.9)
                    actions.append(wait); context.journal.record(context.clock.now_ms, "recovery_decision", context.operation, decision=wait.model_dump(mode="json"))
                    await context.clock.sleep(delay)
                verify = decision(RecoveryAction.VERIFY, len(actions) + 1, "Use the contract's correlation-based verification relationship before any retry", tool=contract.verification.tool, arguments=verify_args, confidence=contract.verification.confidence, evidence=[e.value for e in contract.verification.evidence])
                actions.append(verify); context.journal.record(context.clock.now_ms, "verification_call", contract.verification.tool, arguments=verify_args)
                observed = await context.api.call(contract.verification.tool, verify_args)
                context.journal.record(context.clock.now_ms, "verification_response", contract.verification.tool, response=observed)
                if observed:
                    accept = decision(RecoveryAction.ACCEPT_SUCCESS, len(actions) + 1, "Verification observed the intended correlated effect", confidence=contract.verification.confidence)
                    actions.append(accept)
                    return result(actions, ExternalOutcome.APPLIED, confidence=contract.verification.confidence, latency_ms=context.clock.now_ms - start)
            actions.append(decision(RecoveryAction.ESCALATE, len(actions) + 1, "Verification remained negative but absence is not proof before the consistency bound", confidence=.95))
            return result(actions, ExternalOutcome.UNKNOWN, confidence=.95, latency_ms=context.clock.now_ms - start)
        actions.append(decision(RecoveryAction.ESCALATE, 1, "Non-idempotent ambiguous operation has no observable verification mechanism", confidence=contract.confidence, evidence=[e.value for e in contract.evidence]))
        return result(actions, ExternalOutcome.UNKNOWN, confidence=contract.confidence, latency_ms=context.clock.now_ms - start)

    @staticmethod
    def _mapped_arguments(contract: RecoveryContract, inputs: dict[str, Any]) -> dict[str, Any]:
        mapped: dict[str, Any] = {}
        for source, target in contract.verification.correlation.items():
            source_name, target_name = source.rsplit(".", 1)[-1], target.rsplit(".", 1)[-1]
            if source_name in inputs:
                mapped[target_name] = inputs[source_name]
        if not mapped:
            for key in ("client_reference", "request_id", "message_id", "order_id", "payment_id"):
                if key in inputs:
                    mapped[key] = inputs[key]
        return mapped
