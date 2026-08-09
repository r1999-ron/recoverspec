"""Precise Milestone 3 metric definitions."""

CONTRACT_METRIC_DEFINITIONS = {
    "operation_type_accuracy": "Fraction of operations whose predicted operation-type enum exactly matches annotation.",
    "side_effect_precision": "TP/(TP+FP), treating side-effecting as positive.",
    "side_effect_recall": "TP/(TP+FN), treating side-effecting as positive.",
    "side_effect_f1": "Harmonic mean of side-effect precision and recall.",
    "idempotency_accuracy": "Fraction whose idempotency enum exactly matches annotation.",
    "retry_strategy_accuracy": "Fraction whose retry-strategy enum exactly matches annotation.",
    "verification_tool_recall_at_k": "Fraction where the annotated verification tool occurs among the first k ranked candidates; no-tool cases count correct only when no tool is selected.",
    "verification_argument_mapping_accuracy": "Fraction whose selected fully-qualified verification mapping exactly equals annotation.",
    "compensation_tool_recall_at_1": "Fraction where the annotated compensation tool is ranked first; no-tool cases require no selection.",
    "compensation_argument_mapping_accuracy": "Fraction whose selected fully-qualified compensation mapping exactly equals annotation.",
}

