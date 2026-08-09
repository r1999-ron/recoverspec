from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel


class FaultType(StrEnum):
    NONE = "NONE"
    PRE_EXECUTION_FAILURE = "PRE_EXECUTION_FAILURE"
    POST_COMMIT_RESPONSE_LOSS = "POST_COMMIT_RESPONSE_LOSS"
    POST_COMMIT_SERVER_ERROR = "POST_COMMIT_SERVER_ERROR"
    DELAYED_VISIBILITY = "DELAYED_VISIBILITY"
    PARTIAL_SIDE_EFFECT = "PARTIAL_SIDE_EFFECT"


class FaultPlan(BaseModel):
    fault_type: FaultType
    seed: int
    request_received: bool
    mutation_started: bool
    committed: bool
    response_delivered: bool
    visible_after_ms: float = 0


class ObservableFailure(Exception):
    def __init__(self, message: str, *, status_code: int | None = None) -> None:
        super().__init__(message)
        self.status_code = status_code
