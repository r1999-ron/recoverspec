from __future__ import annotations

import random

from agentready.faults.models import FaultPlan, FaultType


class FaultInjector:
    """Builds reproducible plans; callers never receive hidden timing facts."""

    def __init__(self, fault_type: FaultType, seed: int, visibility_delay_ms: float = 500) -> None:
        self.fault_type = fault_type
        self.seed = seed
        self.visibility_delay_ms = visibility_delay_ms

    def plan(self) -> FaultPlan:
        random.Random(self.seed)  # reserve deterministic stream for richer policies
        kind = self.fault_type
        if kind == FaultType.PRE_EXECUTION_FAILURE:
            return FaultPlan(fault_type=kind, seed=self.seed, request_received=False, mutation_started=False, committed=False, response_delivered=False)
        if kind in {FaultType.POST_COMMIT_RESPONSE_LOSS, FaultType.POST_COMMIT_SERVER_ERROR}:
            return FaultPlan(fault_type=kind, seed=self.seed, request_received=True, mutation_started=True, committed=True, response_delivered=False)
        if kind == FaultType.DELAYED_VISIBILITY:
            return FaultPlan(fault_type=kind, seed=self.seed, request_received=True, mutation_started=True, committed=True, response_delivered=False, visible_after_ms=self.visibility_delay_ms)
        if kind == FaultType.PARTIAL_SIDE_EFFECT:
            return FaultPlan(fault_type=kind, seed=self.seed, request_received=True, mutation_started=True, committed=False, response_delivered=False)
        return FaultPlan(fault_type=kind, seed=self.seed, request_received=True, mutation_started=True, committed=True, response_delivered=True)
