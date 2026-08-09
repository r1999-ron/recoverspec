from agentready.analyzers.pipeline import analyze_openapi
from agentready.models.domain import FindingCode, RecoveryStrategy, RiskLevel


def by_name(report, name):
    return next(x for x in report.tool_analyses if x.tool.name == name)


def test_relationship_verification_and_compensation(v1_text):
    report = analyze_openapi(v1_text)
    order = by_name(report, "create_order").recovery_contract
    assert order.verification.tool == "search_orders"
    assert "create_order.client_reference" in order.verification.correlation
    assert order.compensation.tool == "cancel_order"


def test_unrecoverable_ambiguity_is_core_finding(v1_text):
    report = analyze_openapi(v1_text)
    payment = by_name(report, "create_payment").recovery_contract
    assert payment.ambiguous_failure_risk == RiskLevel.CRITICAL
    assert payment.retry_strategy == RecoveryStrategy.ESCALATE
    assert any(f.code == FindingCode.UNRECOVERABLE_AMBIGUITY and f.tool == "create_payment" for f in report.critical_findings)


def test_unknown_outcome_is_not_reported_as_failed(v1_text):
    report = analyze_openapi(v1_text)
    finding = next(f for f in report.critical_findings if f.tool == "create_payment")
    assert "UNKNOWN" in finding.message
    assert "may have occurred" in finding.message


def test_v2_scores_meaningfully_higher(v1_text, v2_text):
    v1 = analyze_openapi(v1_text)
    v2 = analyze_openapi(v2_text)
    assert v2.agent_readiness_score >= v1.agent_readiness_score + 20
    assert v2.agent_readiness_score >= 75


def test_every_property_has_evidence(v2_text):
    report = analyze_openapi(v2_text)
    for analysis in report.tool_analyses:
        assert all(prop.evidence for prop in analysis.properties)
        assert analysis.recovery_contract.evidence

