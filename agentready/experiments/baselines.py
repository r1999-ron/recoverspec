from __future__ import annotations

from agentready.models.domain import Idempotency
from agentready.reconciliation.engine import RecoveryContext, decision, result
from agentready.runtime.decisions import RecoveryAction
from agentready.runtime.outcomes import ExternalOutcome


class AlwaysRetryStrategy:
    name = "ALWAYS_RETRY"

    async def recover(self, context: RecoveryContext):
        start = context.clock.now_ms
        d = decision(RecoveryAction.RETRY, 1, "Baseline blindly retries every ambiguous result", tool=context.operation, arguments=context.arguments, confidence=1)
        context.journal.record(context.clock.now_ms, "recovery_decision", context.operation, decision=d.model_dump(mode="json"))
        await context.api.call(context.operation, context.arguments)
        unsafe = context.contract is None or context.contract.idempotency in {Idempotency.NON_IDEMPOTENT, Idempotency.UNKNOWN} or (context.contract.idempotency == Idempotency.CONDITIONAL and "idempotency_key" not in context.arguments)
        return result([d], ExternalOutcome.APPLIED, confidence=1, latency_ms=context.clock.now_ms - start, unsafe_retry=unsafe)


class NeverRetryStrategy:
    name = "NEVER_RETRY"

    async def recover(self, context: RecoveryContext):
        d = decision(RecoveryAction.ESCALATE, 1, "Baseline never retries ambiguous operations", confidence=1)
        context.journal.record(context.clock.now_ms, "recovery_decision", context.operation, decision=d.model_dump(mode="json"))
        return result([d], ExternalOutcome.UNKNOWN, confidence=1, latency_ms=0)


class RulesOnlyStrategy:
    name = "RULES_ONLY"

    async def recover(self, context: RecoveryContext):
        contract = context.contract
        if contract and contract.idempotency in {Idempotency.IDEMPOTENT, Idempotency.CONDITIONAL}:
            return await AlwaysRetryStrategy().recover(context)
        return await NeverRetryStrategy().recover(context)
