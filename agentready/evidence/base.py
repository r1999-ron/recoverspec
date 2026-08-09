from __future__ import annotations

from enum import StrEnum
from typing import Any, Protocol

from pydantic import BaseModel, Field


class EvidenceKind(StrEnum):
    OPERATION = "OPERATION"
    IDEMPOTENCY = "IDEMPOTENCY"
    RETRY = "RETRY"
    EVENTUAL_CONSISTENCY = "EVENTUAL_CONSISTENCY"
    FIELD_MAPPING = "FIELD_MAPPING"
    VERIFICATION = "VERIFICATION"
    COMPENSATION = "COMPENSATION"


class EvidenceFact(BaseModel):
    provider: str
    kind: EvidenceKind
    source_ref: str
    text: str
    subject_tool: str | None = None
    source_field: str | None = None
    target_tool: str | None = None
    target_field: str | None = None
    confidence: float = Field(ge=0, le=1)
    deterministic: bool = True
    observations: int | None = None
    compatible_observations: int | None = None


class EvidenceBundle(BaseModel):
    facts: list[EvidenceFact] = Field(default_factory=list)
    raw: dict[str, Any] = Field(default_factory=dict)


class EvidenceProvider(Protocol):
    name: str
    def collect(self, dataset: Any) -> EvidenceBundle: ...

