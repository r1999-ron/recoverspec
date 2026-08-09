from __future__ import annotations

from agentready.models.domain import Idempotency, OperationType, RecoveryStrategy, RiskLevel, ToolAnalysis


def readiness_score(analyses: list[ToolAnalysis]) -> int:
    """Initial heuristic: average per-side-effect operation capability score.

    Each side-effect operation starts at 20 and earns: idempotency 25 (conditional
    18), correlation 15, verification 20, compensation 10, and recoverable policy
    10. Critical ambiguity subtracts 20. Destructive operations without either
    idempotency or verification subtract another 10. Read-only-only APIs score 100.
    """
    scores: list[float] = []
    for analysis in analyses:
        c = analysis.recovery_contract
        if not c.side_effect:
            continue
        score = 20.0
        score += 25 if c.idempotency == Idempotency.IDEMPOTENT else 18 if c.idempotency == Idempotency.CONDITIONAL else 0
        if any(p.property == "correlation_identifiers" and p.value == "AVAILABLE" for p in analysis.properties):
            score += 15
        if c.verification.available:
            score += 20
        if c.compensation.available:
            score += 10
        if c.retry_strategy not in {RecoveryStrategy.ESCALATE, RecoveryStrategy.UNKNOWN}:
            score += 10
        if c.ambiguous_failure_risk == RiskLevel.CRITICAL:
            score -= 20
        if c.operation_type in {OperationType.DELETE, OperationType.EXTERNAL_SIDE_EFFECT} and c.idempotency not in {Idempotency.IDEMPOTENT, Idempotency.CONDITIONAL} and not c.verification.available:
            score -= 10
        scores.append(max(0, min(100, score)))
    return 100 if not scores else round(sum(scores) / len(scores))

