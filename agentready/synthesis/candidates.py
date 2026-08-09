from __future__ import annotations

from pydantic import BaseModel, Field

from agentready.evidence.base import EvidenceFact
from agentready.models.domain import RelationshipType


class RelationshipCandidate(BaseModel):
    source_tool: str
    source_field: str
    target_tool: str
    target_field: str
    relationship_type: RelationshipType
    evidence: list[EvidenceFact] = Field(default_factory=list)
    confidence: float = Field(ge=0, le=1)
    rank: int = 0

