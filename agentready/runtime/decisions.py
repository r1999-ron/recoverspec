from __future__ import annotations

from enum import StrEnum
from typing import Any

from pydantic import BaseModel, Field

from agentready.runtime.outcomes import ExternalOutcome, OutcomeState


class RecoveryAction(StrEnum):
    RETRY = "RETRY"
    VERIFY = "VERIFY"
    WAIT = "WAIT"
    COMPENSATE = "COMPENSATE"
    ACCEPT_SUCCESS = "ACCEPT_SUCCESS"
    ACCEPT_FAILURE = "ACCEPT_FAILURE"
    ESCALATE = "ESCALATE"


class RecoveryDecision(BaseModel):
    action: RecoveryAction
    target_tool: str | None = None
    arguments: dict[str, Any] = Field(default_factory=dict)
    reason: str
    confidence: float = Field(ge=0, le=1)
    evidence: list[str] = Field(default_factory=list)
    attempt_number: int = Field(ge=1)


class RecoveryResult(BaseModel):
    observed_outcome: OutcomeState
    predicted_external_outcome: ExternalOutcome
    recovery_status: OutcomeState
    actions_taken: list[RecoveryDecision] = Field(default_factory=list)
    verification_attempts: int = 0
    retries: int = 0
    compensations: int = 0
    escalated: bool = False
    latency_ms: float = 0
    final_confidence: float = Field(default=0, ge=0, le=1)
    unsafe_retry: bool = False
