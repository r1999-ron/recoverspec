from __future__ import annotations

from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field

from agentready.runtime.decisions import RecoveryDecision
from agentready.runtime.journal import JournalEvent
from agentready.runtime.outcomes import ExternalOutcome, OutcomeState


class ExperimentRecord(BaseModel):
    experiment_id: str
    seed: int
    strategy: str
    operation: str
    fault: str
    inputs: dict[str, Any]
    observed_outcome: OutcomeState
    recovery_actions: list[RecoveryDecision]
    predicted_outcome: ExternalOutcome
    ground_truth: ExternalOutcome
    actual_effect_count: int
    correct_recovery: bool
    duplicate_side_effect: bool
    unsafe_retry: bool
    false_success: bool
    false_failure: bool
    unresolved: bool
    escalated: bool
    unnecessary_escalation: bool
    recovery_calls: int
    recovery_latency_ms: float
    journal: list[JournalEvent] = Field(default_factory=list)
    ground_truth_snapshot: dict[str, Any] = Field(default_factory=dict)


def write_jsonl(path: Path, records: list[ExperimentRecord]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as stream:
        for record in records:
            stream.write(record.model_dump_json() + "\n")


def read_jsonl(path: Path) -> list[ExperimentRecord]:
    return [ExperimentRecord.model_validate_json(line) for line in path.read_text(encoding="utf-8").splitlines() if line]
