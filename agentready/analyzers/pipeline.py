from __future__ import annotations

from typing import Any

from agentready.analyzers.static import classify_operation, detect_idempotency, has_correlation, property_inference, risk_for, side_effect_for
from agentready.graph.relationships import discover_relationships
from agentready.models.domain import APIAnalysisReport, CompensationStrategy, CriticalFinding, Evidence, FindingCode, Idempotency, RecoveryContract, RecoveryStrategy, RelationshipType, RiskLevel, ToolAnalysis, VerificationStrategy
from agentready.parsers.openapi import parse_openapi
from agentready.reporting.scoring import readiness_score


def analyze_openapi(document: dict[str, Any] | str) -> APIAnalysisReport:
    api_name, tools = parse_openapi(document)
    relationships = discover_relationships(tools)
    analyses: list[ToolAnalysis] = []
    findings: list[CriticalFinding] = []
    recommendations: set[str] = set()
    for tool in tools:
        op_type, op_conf, op_ev = classify_operation(tool)
        idem, idem_conf, idem_ev = detect_idempotency(tool, op_type)
        side_effect = side_effect_for(op_type)
        rels = [r for r in relationships if r.source_tool == tool.name]
        verify_rel = next((r for r in rels if r.relationship == RelationshipType.VERIFIES), None)
        comp_rel = next((r for r in rels if r.relationship == RelationshipType.COMPENSATES), None)
        correlation, correlation_names = has_correlation(tool)
        verification = VerificationStrategy(available=verify_rel is not None, tool=verify_rel.target_tool if verify_rel else None, correlation=verify_rel.mappings if verify_rel else {}, confidence=verify_rel.confidence if verify_rel else 0.9, evidence=verify_rel.evidence if verify_rel else [Evidence(source="relationship_graph", value="No reliable verification operation with a shared identifier was found")])
        compensation = CompensationStrategy(available=comp_rel is not None, tool=comp_rel.target_tool if comp_rel else None, mapping=comp_rel.mappings if comp_rel else {}, confidence=comp_rel.confidence if comp_rel else 0.9, evidence=comp_rel.evidence if comp_rel else [Evidence(source="relationship_graph", value="No reliable compensating operation with an identifier mapping was found")])
        risk, risk_conf, risk_ev = risk_for(side_effect, idem, verification.available, correlation)
        if not side_effect or idem == Idempotency.IDEMPOTENT:
            strategy = RecoveryStrategy.SAFE_RETRY
        elif verification.available and correlation:
            strategy = RecoveryStrategy.VERIFY_BEFORE_RETRY
        elif verification.available:
            strategy = RecoveryStrategy.WAIT_AND_VERIFY
        else:
            strategy = RecoveryStrategy.ESCALATE
        strategy_ev = [Evidence(source="decision_rule", value=f"side_effect={side_effect}; idempotency={idem}; verification={verification.available}; correlation={correlation}")]
        properties = [
            property_inference("operation_type", op_type.value, op_conf, op_ev),
            property_inference("side_effect", str(side_effect).lower(), op_conf, op_ev),
            property_inference("idempotency", idem.value, idem_conf, idem_ev),
            property_inference("retry_safety", strategy.value, min(idem_conf, verification.confidence), strategy_ev),
            property_inference("ambiguous_failure_risk", risk.value, risk_conf, risk_ev),
            property_inference("correlation_identifiers", "AVAILABLE" if correlation else "MISSING", 0.96, [Evidence(source="schema_parameters", value=", ".join(correlation_names) if correlation_names else "No request/correlation/transaction/operation identifier found")]),
            property_inference("verification", verification.tool or "UNAVAILABLE", verification.confidence, verification.evidence),
            property_inference("compensation", compensation.tool or "UNAVAILABLE", compensation.confidence, compensation.evidence),
            property_inference("recommended_recovery", strategy.value, risk_conf, strategy_ev),
        ]
        contract_ev = op_ev + idem_ev + strategy_ev
        contract = RecoveryContract(tool=tool.name, operation_type=op_type, side_effect=side_effect, idempotency=idem, ambiguous_failure_risk=risk, retry_strategy=strategy, verification=verification, compensation=compensation, confidence=round(min(op_conf, idem_conf, risk_conf), 2), evidence=contract_ev)
        analysis = ToolAnalysis(tool=tool, properties=properties, relationships=rels, recovery_contract=contract)
        analyses.append(analysis)
        if side_effect and not verification.available and idem not in {Idempotency.IDEMPOTENT, Idempotency.CONDITIONAL}:
            recs = ["Introduce an Idempotency-Key header", "Return a stable request or operation identifier", "Provide get-by-request-id or operation-status lookup", "Provide a compensating operation where reversal is possible"]
            findings.append(CriticalFinding(code=FindingCode.UNRECOVERABLE_AMBIGUITY, tool=tool.name, risk=RiskLevel.CRITICAL, message="A timed-out caller cannot reliably distinguish FAILURE from UNKNOWN (the side effect may have occurred).", evidence=[Evidence(source="combined_analysis", value="side effect + non-idempotent + no verification path")], recommendations=recs))
            recommendations.update(recs)
    report = APIAnalysisReport(api_name=api_name, agent_readiness_score=0, tool_analyses=analyses, critical_findings=findings, recommendations=sorted(recommendations))
    report.agent_readiness_score = readiness_score(analyses)
    return report

