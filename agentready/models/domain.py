from __future__ import annotations

from enum import StrEnum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class OperationType(StrEnum):
    READ = "READ"
    CREATE = "CREATE"
    UPDATE = "UPDATE"
    DELETE = "DELETE"
    EXTERNAL_SIDE_EFFECT = "EXTERNAL_SIDE_EFFECT"
    UNKNOWN = "UNKNOWN"


class Idempotency(StrEnum):
    IDEMPOTENT = "IDEMPOTENT"
    NON_IDEMPOTENT = "NON_IDEMPOTENT"
    CONDITIONAL = "CONDITIONAL"
    UNKNOWN = "UNKNOWN"


class RecoveryStrategy(StrEnum):
    SAFE_RETRY = "SAFE_RETRY"
    VERIFY_BEFORE_RETRY = "VERIFY_BEFORE_RETRY"
    WAIT_AND_VERIFY = "WAIT_AND_VERIFY"
    COMPENSATE = "COMPENSATE"
    ESCALATE = "ESCALATE"
    UNKNOWN = "UNKNOWN"


class RiskLevel(StrEnum):
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"


class RelationshipType(StrEnum):
    VERIFIES = "VERIFIES"
    COMPENSATES = "COMPENSATES"


class FindingCode(StrEnum):
    UNRECOVERABLE_AMBIGUITY = "UNRECOVERABLE_AMBIGUITY"
    DESTRUCTIVE_WITHOUT_PROTECTION = "DESTRUCTIVE_WITHOUT_PROTECTION"


class Evidence(BaseModel):
    source: str
    value: str
    detail: str | None = None


class Inference(BaseModel):
    value: str
    confidence: float = Field(ge=0, le=1)
    evidence: list[Evidence] = Field(min_length=1)


class ToolParameter(BaseModel):
    model_config = ConfigDict(populate_by_name=True, serialize_by_alias=True)
    name: str
    location: str
    required: bool = False
    schema_definition: dict[str, Any] = Field(default_factory=dict, alias="schema")
    description: str | None = None


class ToolResponse(BaseModel):
    model_config = ConfigDict(populate_by_name=True, serialize_by_alias=True)
    status_code: str
    description: str = ""
    schema_definition: dict[str, Any] | None = Field(default=None, alias="schema")


class ToolDefinition(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str
    method: str
    path: str
    summary: str = ""
    description: str = ""
    tags: list[str] = Field(default_factory=list)
    parameters: list[ToolParameter] = Field(default_factory=list)
    request_schema: dict[str, Any] | None = None
    responses: list[ToolResponse] = Field(default_factory=list)
    extensions: dict[str, Any] = Field(default_factory=dict)

    @property
    def input_names(self) -> set[str]:
        names = {p.name.lower() for p in self.parameters}
        if self.request_schema:
            names |= {str(k).lower() for k in self.request_schema.get("properties", {})}
        return names

    @property
    def output_names(self) -> set[str]:
        names: set[str] = set()
        for response in self.responses:
            if response.schema_definition:
                names |= {str(k).lower() for k in response.schema_definition.get("properties", {})}
        return names


class ToolRelationship(BaseModel):
    source_tool: str
    target_tool: str
    relationship: RelationshipType
    mappings: dict[str, str] = Field(default_factory=dict)
    confidence: float = Field(ge=0, le=1)
    evidence: list[Evidence] = Field(min_length=1)


class VerificationStrategy(BaseModel):
    available: bool
    tool: str | None = None
    correlation: dict[str, str] = Field(default_factory=dict)
    confidence: float = Field(ge=0, le=1)
    evidence: list[Evidence] = Field(min_length=1)


class CompensationStrategy(BaseModel):
    available: bool
    tool: str | None = None
    mapping: dict[str, str] = Field(default_factory=dict)
    confidence: float = Field(ge=0, le=1)
    evidence: list[Evidence] = Field(min_length=1)


class RecoveryContract(BaseModel):
    tool: str
    operation_type: OperationType
    side_effect: bool
    idempotency: Idempotency
    ambiguous_failure_risk: RiskLevel
    retry_strategy: RecoveryStrategy
    verification: VerificationStrategy
    compensation: CompensationStrategy
    confidence: float = Field(ge=0, le=1)
    evidence: list[Evidence] = Field(min_length=1)


class PropertyInference(BaseModel):
    property: str
    value: str
    confidence: float = Field(ge=0, le=1)
    evidence: list[Evidence] = Field(min_length=1)


class ToolAnalysis(BaseModel):
    tool: ToolDefinition
    properties: list[PropertyInference]
    relationships: list[ToolRelationship] = Field(default_factory=list)
    recovery_contract: RecoveryContract


class CriticalFinding(BaseModel):
    code: FindingCode
    tool: str
    risk: RiskLevel
    message: str
    evidence: list[Evidence] = Field(min_length=1)
    recommendations: list[str] = Field(default_factory=list)


class APIAnalysisReport(BaseModel):
    api_name: str
    agent_readiness_score: int = Field(ge=0, le=100)
    score_label: str = "Initial deterministic heuristic; not scientifically validated"
    tool_analyses: list[ToolAnalysis]
    critical_findings: list[CriticalFinding]
    recommendations: list[str]
