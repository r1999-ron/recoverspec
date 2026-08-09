from __future__ import annotations

from typing import Any


CONTRASTS = (("openapi_docs", "openapi"), ("openapi_source", "openapi"), ("openapi_traces", "openapi"), ("all", "all_minus_docs"), ("all", "all_minus_source"), ("all", "all_minus_traces"))


def build_ablation(configurations: dict[str, Any]) -> dict[str, Any]:
    rows = []
    for treatment, control in CONTRASTS:
        t, c = configurations[treatment], configurations[control]
        rows.append({"treatment": treatment, "control": control, "contract_correct_delta": t["contract_metrics"].get("contract_correct", 0) - c["contract_metrics"].get("contract_correct", 0), "verification_recall_delta": t["contract_metrics"].get("verification_tool_recall_at_1", 0) - c["contract_metrics"].get("verification_tool_recall_at_1", 0), "mapping_accuracy_delta": t["contract_metrics"].get("verification_argument_mapping_accuracy", 0) - c["contract_metrics"].get("verification_argument_mapping_accuracy", 0), "recovery_accuracy_delta": t["runtime_metrics"]["recovery_accuracy"] - c["runtime_metrics"]["recovery_accuracy"]})
    return {"contrasts": rows, "interpretation": "Observed deltas are descriptive benchmark results and do not establish causal generalization beyond these fixtures."}

