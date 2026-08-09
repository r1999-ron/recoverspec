from __future__ import annotations

from agentready.analyzers.static import classify_operation, detect_idempotency
from agentready.evidence.base import EvidenceBundle, EvidenceFact, EvidenceKind
from agentready.graph.relationships import discover_relationships


class OpenAPIEvidenceProvider:
    name = "openapi"

    def collect(self, dataset) -> EvidenceBundle:
        facts = []
        for tool in dataset.tools:
            op, confidence, evidence = classify_operation(tool)
            facts.append(EvidenceFact(provider=self.name, kind=EvidenceKind.OPERATION, source_ref=f"openapi:{tool.name}", text="; ".join(e.value for e in evidence), subject_tool=tool.name, confidence=confidence))
            idem, confidence, evidence = detect_idempotency(tool, op)
            facts.append(EvidenceFact(provider=self.name, kind=EvidenceKind.IDEMPOTENCY, source_ref=f"openapi:{tool.name}", text=f"{idem.value}: " + "; ".join(e.value for e in evidence), subject_tool=tool.name, confidence=confidence))
        for rel in discover_relationships(dataset.tools):
            kind = EvidenceKind.VERIFICATION if rel.relationship.value == "VERIFIES" else EvidenceKind.COMPENSATION
            for source, target in rel.mappings.items():
                facts.append(EvidenceFact(provider=self.name, kind=kind, source_ref=f"openapi:{rel.source_tool}->{rel.target_tool}", text=str(rel.mappings), subject_tool=rel.source_tool, source_field=source.rsplit(".", 1)[-1], target_tool=rel.target_tool, target_field=target.rsplit(".", 1)[-1], confidence=rel.confidence))
        return EvidenceBundle(facts=facts, raw={"tools": [t.model_dump(mode="json") for t in dataset.tools]})

