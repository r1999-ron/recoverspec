from __future__ import annotations

from collections import defaultdict
from typing import Any

from agentready.benchmark.dataset import BenchmarkDataset
from agentready.models.domain import RecoveryContract, RelationshipType


PROPERTY_METRICS = ("operation_type_accuracy", "idempotency_accuracy", "retry_strategy_accuracy", "verification_argument_mapping_accuracy", "compensation_argument_mapping_accuracy")


def evaluate_contracts(dataset: BenchmarkDataset, contracts: dict[str, RecoveryContract], graph: list[dict[str, Any]]) -> list[dict[str, Any]]:
    rows = []
    ranked: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    for candidate in graph:
        ranked[(candidate["source_tool"], candidate["relationship_type"])].append(candidate)
    for values in ranked.values():
        values.sort(key=lambda row: row["rank"])
    for name, truth in dataset.ground_truth.items():
        predicted = contracts[name]
        verify_tools = [c["target_tool"] for c in ranked[(name, RelationshipType.VERIFIES.value)]]
        comp_tools = [c["target_tool"] for c in ranked[(name, RelationshipType.COMPENSATES.value)]]
        row = {
            "dataset": dataset.metadata.name, "domain": dataset.metadata.domain, "tool": name, "difficulty": truth.difficulty.value,
            "operation_type_accuracy": predicted.operation_type == truth.operation_type,
            "side_effect_true": truth.side_effect, "side_effect_predicted": predicted.side_effect,
            "idempotency_accuracy": predicted.idempotency == truth.idempotency,
            "retry_strategy_accuracy": predicted.retry_strategy == truth.retry_strategy,
            "verification_argument_mapping_accuracy": predicted.verification.correlation == truth.verification.mapping,
            "compensation_argument_mapping_accuracy": predicted.compensation.mapping == truth.compensation.mapping,
            "confidence": predicted.confidence,
        }
        for k in (1, 3, 5):
            row[f"verification_tool_recall_at_{k}"] = (not verify_tools) if truth.verification.tool is None else truth.verification.tool in verify_tools[:k]
        row["compensation_tool_recall_at_1"] = (not comp_tools) if truth.compensation.tool is None else truth.compensation.tool in comp_tools[:1]
        # Calibration target is exact correctness over actionable recovery properties.
        row["contract_correct"] = all(row[m] for m in PROPERTY_METRICS) and row["verification_tool_recall_at_1"] and row["compensation_tool_recall_at_1"]
        rows.append(row)
    return rows


def summarize_contract_rows(rows: list[dict[str, Any]]) -> dict[str, Any]:
    if not rows:
        return {"count": 0}
    result: dict[str, Any] = {"count": len(rows)}
    boolean_metrics = [key for key, value in rows[0].items() if isinstance(value, bool) and key not in {"side_effect_true", "side_effect_predicted"}]
    for metric in boolean_metrics:
        result[metric] = sum(bool(r[metric]) for r in rows) / len(rows)
    tp = sum(r["side_effect_true"] and r["side_effect_predicted"] for r in rows)
    fp = sum(not r["side_effect_true"] and r["side_effect_predicted"] for r in rows)
    fn = sum(r["side_effect_true"] and not r["side_effect_predicted"] for r in rows)
    precision = tp / (tp + fp) if tp + fp else 0
    recall = tp / (tp + fn) if tp + fn else 0
    result.update(side_effect_precision=precision, side_effect_recall=recall, side_effect_f1=2 * precision * recall / (precision + recall) if precision + recall else 0)
    return result
