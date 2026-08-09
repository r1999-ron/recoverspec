from __future__ import annotations

from copy import deepcopy
from dataclasses import dataclass
from typing import Any

from agentready.environments.mini_commerce.state import AuthoritativeState
from agentready.runtime.outcomes import ExternalOutcome


@dataclass(frozen=True)
class GroundTruth:
    outcome: ExternalOutcome
    actual_effect_count: int
    duplicate_side_effect: bool
    snapshot: dict[str, Any]


class MiniCommerceEvaluator:
    """Privileged capability constructed by the harness, never passed to strategies."""

    def __init__(self, state: AuthoritativeState) -> None:
        self.__state = state

    def evaluate(self, operation: str, inputs: dict[str, Any]) -> GroundTruth:
        if "order" in operation:
            effects = [x for x in self.__state.orders.values() if x.get("client_reference") == inputs.get("client_reference")]
            partial = any(not x.get("complete", True) for x in effects)
            snapshot = {"orders": deepcopy(effects)}
        elif "payment" in operation:
            effects = [x for x in self.__state.payments.values() if x.get("request_id") == inputs.get("request_id")]
            partial, snapshot = False, {"payments": deepcopy(effects)}
        else:
            effects = [x for x in self.__state.messages.values() if x.get("request_id") == inputs.get("request_id")]
            partial, snapshot = False, {"messages": deepcopy(effects)}
        outcome = ExternalOutcome.PARTIAL if partial else ExternalOutcome.APPLIED if effects else ExternalOutcome.NOT_APPLIED
        return GroundTruth(outcome=outcome, actual_effect_count=len(effects), duplicate_side_effect=len(effects) > 1, snapshot=snapshot)
