from __future__ import annotations

from collections import defaultdict

from agentready.evidence.base import EvidenceFact, EvidenceKind
from agentready.models.domain import RelationshipType
from agentready.synthesis.candidates import RelationshipCandidate


class CandidateRelationshipGraph:
    def __init__(self, facts: list[EvidenceFact]) -> None:
        grouped: dict[tuple[str, str, str, str, RelationshipType], list[EvidenceFact]] = defaultdict(list)
        for fact in facts:
            if not all((fact.subject_tool, fact.source_field, fact.target_tool, fact.target_field)):
                continue
            rel = RelationshipType.COMPENSATES if fact.kind == EvidenceKind.COMPENSATION else RelationshipType.VERIFIES
            grouped[(fact.subject_tool, fact.source_field, fact.target_tool, fact.target_field, rel)].append(fact)  # type: ignore[arg-type]
        self.candidates = []
        for (source, sf, target, tf, rel), evidence in grouped.items():
            # Independent-source support increases score without allowing duplicate facts to exceed one.
            by_provider = {item.provider: item.confidence for item in evidence}
            confidence = 1.0
            for score in by_provider.values():
                confidence *= 1 - score
            self.candidates.append(RelationshipCandidate(source_tool=source, source_field=sf, target_tool=target, target_field=tf, relationship_type=rel, evidence=evidence, confidence=round(1 - confidence, 4)))
        for source in {c.source_tool for c in self.candidates}:
            for rel in RelationshipType:
                ranked = sorted((c for c in self.candidates if c.source_tool == source and c.relationship_type == rel), key=lambda c: (-c.confidence, c.target_tool, c.target_field))
                for rank, candidate in enumerate(ranked, 1):
                    candidate.rank = rank

    def ranked(self, source_tool: str, relationship: RelationshipType) -> list[RelationshipCandidate]:
        return sorted((c for c in self.candidates if c.source_tool == source_tool and c.relationship_type == relationship), key=lambda c: c.rank)

