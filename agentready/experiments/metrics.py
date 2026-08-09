from __future__ import annotations

import math
from collections import defaultdict
from statistics import mean
from typing import Callable

from agentready.experiments.results import ExperimentRecord


RATE_FIELDS: dict[str, Callable[[ExperimentRecord], bool]] = {
    "recovery_accuracy": lambda r: r.correct_recovery,
    "unsafe_retry_rate": lambda r: r.unsafe_retry,
    "duplicate_side_effect_rate": lambda r: r.duplicate_side_effect,
    "false_success_rate": lambda r: r.false_success,
    "false_failure_rate": lambda r: r.false_failure,
    "unresolved_rate": lambda r: r.unresolved,
    "unnecessary_escalation_rate": lambda r: r.unnecessary_escalation,
}


def wilson_interval(successes: int, count: int, z: float = 1.96) -> tuple[float, float]:
    if count == 0:
        return 0.0, 0.0
    p = successes / count
    denominator = 1 + z * z / count
    center = (p + z * z / (2 * count)) / denominator
    margin = z * math.sqrt(p * (1 - p) / count + z * z / (4 * count * count)) / denominator
    return max(0, center - margin), min(1, center + margin)


def summarize(records: list[ExperimentRecord]) -> dict[str, dict[str, object]]:
    grouped: dict[str, list[ExperimentRecord]] = defaultdict(list)
    for record in records:
        grouped[record.strategy].append(record)
    output: dict[str, dict[str, object]] = {}
    for strategy, rows in sorted(grouped.items()):
        metrics: dict[str, object] = {"count": len(rows)}
        for name, predicate in RATE_FIELDS.items():
            successes = sum(predicate(row) for row in rows)
            metrics[name] = {"rate": successes / len(rows), "count": successes, "ci95": wilson_interval(successes, len(rows))}
        latencies = sorted(row.recovery_latency_ms for row in rows)
        p95_index = max(0, math.ceil(.95 * len(latencies)) - 1)
        metrics["average_recovery_calls"] = mean(row.recovery_calls for row in rows)
        metrics["recovery_latency_ms"] = {"mean": mean(latencies), "p95": latencies[p95_index]}
        output[strategy] = metrics
    return output


METRIC_DEFINITIONS = {
    "recovery_accuracy": "Predicted external outcome exactly equals authoritative ground truth.",
    "duplicate_side_effect_rate": "Recovery produced more than one logical effect for one intended operation; repeated calls collapsed by idempotency do not count.",
    "unsafe_retry_rate": "At least one retry occurred while the original result was ambiguous, effective idempotency was absent/unknown, and verification had not established retry safety.",
    "false_success_rate": "Predicted APPLIED when the intended complete effect was not authoritative ground truth.",
    "false_failure_rate": "Predicted NOT_APPLIED when authoritative ground truth was APPLIED.",
    "unresolved_rate": "Predicted UNKNOWN or ended UNRESOLVED.",
    "unnecessary_escalation_rate": "Escalated despite a completed ordinary API verification establishing the outcome; labels are deliberately conservative.",
    "average_recovery_calls": "Mean API calls after the initial ambiguous observation (verification, retry, or compensation).",
    "recovery_latency": "Virtual elapsed milliseconds from ambiguity observation to final decision; report mean and nearest-rank p95.",
}
