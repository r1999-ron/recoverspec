from __future__ import annotations

from enum import StrEnum


class OutcomeState(StrEnum):
    PENDING = "PENDING"
    EXECUTING = "EXECUTING"
    CONFIRMED_SUCCESS = "CONFIRMED_SUCCESS"
    CONFIRMED_FAILURE = "CONFIRMED_FAILURE"
    UNKNOWN = "UNKNOWN"
    RECONCILING = "RECONCILING"
    UNRESOLVED = "UNRESOLVED"


class ExternalOutcome(StrEnum):
    APPLIED = "APPLIED"
    NOT_APPLIED = "NOT_APPLIED"
    PARTIAL = "PARTIAL"
    UNKNOWN = "UNKNOWN"
