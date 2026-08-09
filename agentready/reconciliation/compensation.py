from __future__ import annotations

from typing import Any

from agentready.models.domain import RecoveryContract
from agentready.reconciliation.engine import RecoveryContext, decision
from agentready.runtime.decisions import RecoveryAction, RecoveryDecision


class CompensationExecutor:
    """Executes one contract-linked compensation as an ordinary journaled API call."""

    async def execute(self, context: RecoveryContext, successful_response: dict[str, Any], attempt: int = 1) -> RecoveryDecision:
        contract: RecoveryContract | None = context.contract
        if not contract or not contract.compensation.available or not contract.compensation.tool:
            raise ValueError("contract has no compensation capability")
        arguments: dict[str, Any] = {}
        combined = {**context.arguments, **successful_response}
        for source, target in contract.compensation.mapping.items():
            source_name, target_name = source.rsplit(".", 1)[-1], target.rsplit(".", 1)[-1]
            if source_name in combined:
                arguments[target_name] = combined[source_name]
        action = decision(RecoveryAction.COMPENSATE, attempt, "Execute the compensation relationship declared by the recovery contract", tool=contract.compensation.tool, arguments=arguments, confidence=contract.compensation.confidence, evidence=[e.value for e in contract.compensation.evidence])
        context.journal.record(context.clock.now_ms, "recovery_decision", context.operation, decision=action.model_dump(mode="json"))
        await context.api.call(contract.compensation.tool, arguments)
        context.journal.record(context.clock.now_ms, "compensation_response", contract.compensation.tool, arguments=arguments)
        return action
