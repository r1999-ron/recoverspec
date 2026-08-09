from __future__ import annotations

from typing import Any


BUCKETS = ((0, .5), (.5, .6), (.6, .7), (.7, .8), (.8, .9), (.9, 1.0000001))


def calibration_report(rows: list[dict[str, Any]]) -> dict[str, Any]:
    buckets = []
    total, weighted_error = len(rows), 0.0
    for low, high in BUCKETS:
        selected = [r for r in rows if low <= r["confidence"] < high]
        if not selected:
            continue
        predicted = sum(r["confidence"] for r in selected) / len(selected)
        empirical = sum(r["contract_correct"] for r in selected) / len(selected)
        weighted_error += len(selected) * abs(predicted - empirical)
        buckets.append({"range": f"{low:.1f}-{min(high, 1):.1f}", "count": len(selected), "mean_predicted_confidence": predicted, "empirical_accuracy": empirical, "absolute_gap": abs(predicted - empirical)})
    return {"count": total, "expected_calibration_error": weighted_error / total if total else 0, "buckets": buckets, "warning": "Confidence is a synthesis score; probabilistic calibration is not claimed."}

