from __future__ import annotations

import re

from agentready.evidence.base import EvidenceBundle, EvidenceFact, EvidenceKind


KEYWORDS = {
    EvidenceKind.IDEMPOTENCY: ("idempoten", "deduplic"), EvidenceKind.RETRY: ("retry", "repeat"),
    EvidenceKind.EVENTUAL_CONSISTENCY: ("eventual", "visible", "propagat"), EvidenceKind.VERIFICATION: ("verify", "lookup", "find", "status", "search"),
    EvidenceKind.COMPENSATION: ("compensat", "cancel", "refund", "reverse", "terminate", "close"), EvidenceKind.FIELD_MAPPING: ("maps to", "stored as", "same as", "correlat", "corresponds"),
}


class DocumentationEvidenceProvider:
    name = "documentation"

    def collect(self, dataset) -> EvidenceBundle:
        facts = []
        tools = {t.name: t for t in dataset.tools}
        tool_names = set(tools)
        for line_no, paragraph in enumerate(re.split(r"\n\s*\n", dataset.documentation), 1):
            compact = " ".join(paragraph.split())
            lower = compact.lower()
            mentioned = sorted((name for name in tool_names if name.lower() in lower), key=lambda name: lower.index(name.lower()))
            writes = [name for name in mentioned if tools[name].method not in {"GET", "HEAD", "OPTIONS"}]
            reads = [name for name in mentioned if tools[name].method in {"GET", "HEAD", "OPTIONS"}]
            source, verify_target = (writes[0] if writes else None), (reads[0] if reads else None)
            quoted = [value for value in re.findall(r"`([A-Za-z_][A-Za-z0-9_]*)`", compact) if value not in tool_names]
            pairs = list(zip(quoted[0::2], quoted[1::2]))
            sentences = re.split(r"(?<=[.!?])\s+", compact)
            for sentence_index, sentence in enumerate(sentences, 1):
                sentence_lower = sentence.lower()
                sentence_tools = [name for name in mentioned if name.lower() in sentence_lower]
                sentence_fields = [value for value in re.findall(r"`([A-Za-z_][A-Za-z0-9_]*)`", sentence) if value not in tool_names]
                for kind, words in KEYWORDS.items():
                    if any(word in sentence_lower for word in words):
                        facts.append(EvidenceFact(provider=self.name, kind=kind, source_ref=f"docs.md:span-{line_no}.{sentence_index}", text=sentence[:500], subject_tool=sentence_tools[0] if sentence_tools else source, confidence=.78 if sentence_tools or source else .58))
            for pair_index, (source_field, target_field) in enumerate(pairs, 1):
                # Map prose field aliases to the paragraph's state-changing and lookup operations.
                if source and verify_target:
                    facts.append(EvidenceFact(provider=self.name, kind=EvidenceKind.VERIFICATION, source_ref=f"docs.md:mapping-{line_no}.{pair_index}", text=compact[:500], subject_tool=source, source_field=source_field, target_tool=verify_target, target_field=target_field, confidence=.86))
                compensation_targets = [name for name in writes[1:] if any(word in name.lower() for word in ("cancel", "refund", "reverse", "terminate", "close"))]
                if source and compensation_targets and pair_index == len(pairs):
                    target = compensation_targets[0]
                    facts.append(EvidenceFact(provider=self.name, kind=EvidenceKind.COMPENSATION, source_ref=f"docs.md:compensation-{line_no}.{pair_index}", text=compact[:500], subject_tool=source, source_field=source_field, target_tool=target, target_field=target_field, confidence=.84))
        return EvidenceBundle(facts=facts)
