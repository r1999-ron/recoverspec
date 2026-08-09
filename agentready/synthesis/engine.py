from __future__ import annotations

from enum import StrEnum
from typing import Protocol

from pydantic import BaseModel, Field

from agentready.analyzers.static import classify_operation, detect_idempotency, risk_for, side_effect_for
from agentready.evidence.base import EvidenceFact, EvidenceKind, EvidenceProvider
from agentready.evidence.documentation import DocumentationEvidenceProvider
from agentready.evidence.openapi import OpenAPIEvidenceProvider
from agentready.evidence.source_code import SourceCodeEvidenceProvider
from agentready.evidence.traces import TraceEvidenceProvider
from agentready.models.domain import CompensationStrategy, Evidence, Idempotency, OperationType, RecoveryContract, RecoveryStrategy, RelationshipType, VerificationStrategy
from agentready.synthesis.relationship_graph import CandidateRelationshipGraph


class SynthesisStrategy(StrEnum):
    RULES_ONLY = "RULES_ONLY"
    LLM_ONLY = "LLM_ONLY"
    HYBRID = "HYBRID"


class SynthesisConfig(BaseModel):
    strategy: SynthesisStrategy = SynthesisStrategy.RULES_ONLY
    use_openapi: bool = True
    use_documentation: bool = False
    use_source_code: bool = False
    use_traces: bool = False
    model: str | None = None
    prompt_version: str = "m3-v1"
    confidence_threshold: float | None = None

    @property
    def provider_names(self) -> list[str]:
        return [name for name, enabled in (("openapi", self.use_openapi), ("documentation", self.use_documentation), ("source_code", self.use_source_code), ("traces", self.use_traces)) if enabled]


class SemanticReasoner(Protocol):
    def synthesize(self, dataset, facts: list[EvidenceFact], config: SynthesisConfig) -> dict[str, RecoveryContract]: ...


class SynthesisOutput(BaseModel):
    contracts: dict[str, RecoveryContract]
    graph: list[dict]
    evidence: list[EvidenceFact]
    llm_available: bool = False


class SynthesisEngine:
    def __init__(self, reasoner: SemanticReasoner | None = None, providers: dict[str, EvidenceProvider] | None = None) -> None:
        self.reasoner = reasoner
        self.providers = providers or {"openapi": OpenAPIEvidenceProvider(), "documentation": DocumentationEvidenceProvider(), "source_code": SourceCodeEvidenceProvider(), "traces": TraceEvidenceProvider()}

    def synthesize(self, dataset, config: SynthesisConfig) -> SynthesisOutput:
        facts = [fact for name in config.provider_names for fact in self.providers[name].collect(dataset).facts]
        graph = CandidateRelationshipGraph(facts)
        if config.strategy == SynthesisStrategy.LLM_ONLY:
            contracts = self.reasoner.synthesize(dataset, facts, config) if self.reasoner else {t.name: self._unknown(t.name, "LLM reasoner unavailable") for t in dataset.tools}
        else:
            contracts = {tool.name: self._rules_contract(tool, facts, graph, config) for tool in dataset.tools}
            if config.strategy == SynthesisStrategy.HYBRID and self.reasoner:
                semantic = self.reasoner.synthesize(dataset, facts, config)
                contracts = {name: self._merge(contracts[name], semantic.get(name)) for name in contracts}
        return SynthesisOutput(contracts=contracts, graph=[c.model_dump(mode="json") for c in graph.candidates], evidence=facts, llm_available=self.reasoner is not None)

    def _rules_contract(self, tool, facts, graph, config) -> RecoveryContract:
        op, op_conf, op_ev = classify_operation(tool)
        idem, idem_conf, idem_ev = detect_idempotency(tool, op)
        relevant = [f for f in facts if f.subject_tool == tool.name]
        doc_idem = [f for f in relevant if f.kind == EvidenceKind.IDEMPOTENCY and f.provider == "documentation"]
        text = " ".join(f.text.lower() for f in doc_idem)
        if "not idempotent" in text or "non-idempotent" in text:
            idem, idem_conf = Idempotency.NON_IDEMPOTENT, max(idem_conf, .82)
        elif "conditionally idempotent" in text or "deduplic" in text:
            idem, idem_conf = Idempotency.CONDITIONAL, max(idem_conf, .82)
        verify_candidates = graph.ranked(tool.name, RelationshipType.VERIFIES)
        comp_candidates = graph.ranked(tool.name, RelationshipType.COMPENSATES)
        verify = verify_candidates[0] if verify_candidates else None
        comp = comp_candidates[0] if comp_candidates else None
        verification = VerificationStrategy(available=verify is not None, tool=verify.target_tool if verify else None, correlation={f"{tool.name}.{verify.source_field}": f"{verify.target_tool}.{verify.target_field}"} if verify else {}, confidence=verify.confidence if verify else .5, evidence=self._evidence(verify.evidence if verify else [], "No verification candidate"))
        compensation = CompensationStrategy(available=comp is not None, tool=comp.target_tool if comp else None, mapping={f"{tool.name}.{comp.source_field}": f"{comp.target_tool}.{comp.target_field}"} if comp else {}, confidence=comp.confidence if comp else .5, evidence=self._evidence(comp.evidence if comp else [], "No compensation candidate"))
        side_effect = side_effect_for(op)
        eventually_consistent = any(f.kind == EvidenceKind.EVENTUAL_CONSISTENCY for f in relevant)
        if not side_effect or idem == Idempotency.IDEMPOTENT or (idem == Idempotency.CONDITIONAL and not verification.available):
            strategy = RecoveryStrategy.SAFE_RETRY
        elif verification.available:
            strategy = RecoveryStrategy.WAIT_AND_VERIFY if eventually_consistent else RecoveryStrategy.VERIFY_BEFORE_RETRY
        else:
            strategy = RecoveryStrategy.ESCALATE
        risk, risk_conf, _ = risk_for(side_effect, idem, verification.available, bool(verification.correlation))
        confidence = min(op_conf, idem_conf, max(verification.confidence if side_effect and idem != Idempotency.IDEMPOTENT else 1, .5), risk_conf)
        if config.confidence_threshold is not None and confidence < config.confidence_threshold:
            strategy = RecoveryStrategy.ESCALATE
        evidence = op_ev + idem_ev + [Evidence(source="synthesis_config", value=",".join(config.provider_names), detail=config.strategy.value)]
        return RecoveryContract(tool=tool.name, operation_type=op, side_effect=side_effect, idempotency=idem, ambiguous_failure_risk=risk, retry_strategy=strategy, verification=verification, compensation=compensation, confidence=round(confidence, 4), evidence=evidence)

    @staticmethod
    def _evidence(facts: list[EvidenceFact], fallback: str) -> list[Evidence]:
        return [Evidence(source=f.provider, value=f.text, detail=f.source_ref) for f in facts] or [Evidence(source="candidate_graph", value=fallback)]

    @staticmethod
    def _unknown(name: str, reason: str) -> RecoveryContract:
        ev = [Evidence(source="llm", value=reason)]
        return RecoveryContract(tool=name, operation_type=OperationType.UNKNOWN, side_effect=False, idempotency=Idempotency.UNKNOWN, ambiguous_failure_risk="CRITICAL", retry_strategy=RecoveryStrategy.ESCALATE, verification=VerificationStrategy(available=False, confidence=0, evidence=ev), compensation=CompensationStrategy(available=False, confidence=0, evidence=ev), confidence=0, evidence=ev)

    @staticmethod
    def _merge(static: RecoveryContract, semantic: RecoveryContract | None) -> RecoveryContract:
        if semantic is None:
            return static
        # Preserve deterministic facts and use semantic output only when more confident.
        return semantic if semantic.confidence > static.confidence else static
