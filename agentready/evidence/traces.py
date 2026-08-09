from __future__ import annotations

from collections import Counter, defaultdict
from typing import Any

from agentready.evidence.base import EvidenceBundle, EvidenceFact, EvidenceKind


class TraceEvidenceProvider:
    name = "traces"

    def collect(self, dataset) -> EvidenceBundle:
        counts: Counter[tuple[str, str, str, str]] = Counter()
        compatible: Counter[tuple[str, str, str, str]] = Counter()
        sessions: dict[str, list[dict[str, Any]]] = defaultdict(list)
        for event in dataset.traces:
            sessions[str(event.get("session", "default"))].append(event)
        for events in sessions.values():
            # Historical call order is evidence: only a later call can verify an earlier call.
            for left_index, left in enumerate(events):
                for right in events[left_index + 1:]:
                    if left.get("operation") == right.get("operation"):
                        continue
                    for sf, sv in left.get("inputs", {}).items():
                        for tf, tv in right.get("inputs", {}).items():
                            key = (left["operation"], sf, right["operation"], tf)
                            compatible[key] += 1
                            if sv == tv and sv is not None:
                                counts[key] += 1
        facts = []
        for (source, sf, target, tf), observed in counts.items():
            total = compatible[(source, sf, target, tf)]
            ratio = observed / total
            if observed >= 2 and ratio >= .6:
                facts.append(EvidenceFact(provider=self.name, kind=EvidenceKind.VERIFICATION, source_ref=f"traces:{source}.{sf}->{target}.{tf}", text=f"candidate mapping observed in {observed} of {total} compatible traces", subject_tool=source, source_field=sf, target_tool=target, target_field=tf, confidence=min(.98, .5 + .5 * ratio), deterministic=True, observations=observed, compatible_observations=total))
        return EvidenceBundle(facts=facts)
