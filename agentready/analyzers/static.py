from __future__ import annotations

import re

from agentready.models.domain import Evidence, Idempotency, OperationType, PropertyInference, RiskLevel, ToolDefinition

READ = {"get", "list", "search", "find", "lookup", "status", "query", "retrieve"}
CREATE = {"create", "add", "place", "submit", "open"}
UPDATE = {"update", "modify", "set", "patch", "replace"}
DELETE = {"delete", "remove", "cancel", "revoke"}
EXTERNAL = {"send", "pay", "payment", "charge", "email", "message", "publish", "deploy", "transfer", "refund"}
IDEMPOTENCY_NAMES = {"idempotency-key", "idempotency_key", "idempotencykey"}
CORRELATION_NAMES = {"request-id", "request_id", "requestid", "correlation-id", "correlation_id", "correlationid", "client-reference", "client_reference", "clientreference", "transaction-id", "transaction_id", "transactionid", "operation-id", "operation_id", "operationid"}


def tokens(tool: ToolDefinition) -> set[str]:
    text = " ".join([tool.name, tool.path, tool.summary, tool.description, *tool.tags])
    text = re.sub(r"([a-z])([A-Z])", r"\1 \2", text).lower()
    return {x for x in re.split(r"[^a-z0-9]+", text) if x}


def classify_operation(tool: ToolDefinition) -> tuple[OperationType, float, list[Evidence]]:
    words = tokens(tool)
    ev = [Evidence(source="http_method", value=tool.method), Evidence(source="operation", value=f"{tool.name} {tool.path}")]
    if words & READ or tool.method in {"GET", "HEAD", "OPTIONS"}:
        value = OperationType.READ
        confidence = 0.98 if tool.method in {"GET", "HEAD"} else 0.92
        ev.append(Evidence(source="semantic_tokens", value=", ".join(sorted(words & READ)) or "safe HTTP method"))
    elif words & EXTERNAL:
        value, confidence = OperationType.EXTERNAL_SIDE_EFFECT, 0.94
        ev.append(Evidence(source="semantic_tokens", value=", ".join(sorted(words & EXTERNAL))))
    elif words & DELETE or tool.method == "DELETE":
        value, confidence = OperationType.DELETE, 0.95
    elif words & UPDATE or tool.method in {"PUT", "PATCH"}:
        value, confidence = OperationType.UPDATE, 0.9
    elif words & CREATE or tool.method == "POST":
        value, confidence = OperationType.CREATE, 0.86 if tool.method == "POST" else 0.93
    else:
        value, confidence = OperationType.UNKNOWN, 0.45
    return value, confidence, ev


def detect_idempotency(tool: ToolDefinition, op_type: OperationType) -> tuple[Idempotency, float, list[Evidence]]:
    names = {p.name.lower() for p in tool.parameters}
    words = tokens(tool)
    ev = [Evidence(source="http_method", value=tool.method)]
    key = sorted(names & IDEMPOTENCY_NAMES)
    if key:
        ev.append(Evidence(source="parameter", value=key[0], detail="Explicit idempotency mechanism"))
        return Idempotency.CONDITIONAL, 0.97, ev
    if tool.extensions.get("x-idempotent") is True:
        ev.append(Evidence(source="x-idempotent", value="true"))
        return Idempotency.IDEMPOTENT, 0.98, ev
    if "idempotent" in words and not ({"not", "non"} & words):
        ev.append(Evidence(source="description", value="declares idempotent semantics"))
        return Idempotency.IDEMPOTENT, 0.88, ev
    if tool.method in {"GET", "HEAD", "OPTIONS", "PUT", "DELETE"}:
        ev.append(Evidence(source="http_semantics", value=f"{tool.method} is defined as idempotent", detail="Idempotent does not imply harmless"))
        return Idempotency.IDEMPOTENT, 0.87, ev
    if tool.method == "POST" and op_type != OperationType.READ:
        ev.append(Evidence(source="schema", value="No idempotency key found"))
        return Idempotency.NON_IDEMPOTENT, 0.88, ev
    ev.append(Evidence(source="schema", value="No explicit idempotency semantics found"))
    return Idempotency.UNKNOWN, 0.55, ev


def has_correlation(tool: ToolDefinition) -> tuple[bool, list[str]]:
    names = tool.input_names | tool.output_names
    matches = sorted(names & CORRELATION_NAMES)
    return bool(matches), matches


def side_effect_for(op_type: OperationType) -> bool:
    return op_type not in {OperationType.READ, OperationType.UNKNOWN}


def risk_for(side_effect: bool, idem: Idempotency, verification: bool, correlation: bool) -> tuple[RiskLevel, float, list[Evidence]]:
    ev = [Evidence(source="side_effect", value=str(side_effect).lower()), Evidence(source="idempotency", value=idem.value), Evidence(source="verification", value=str(verification).lower()), Evidence(source="correlation", value=str(correlation).lower())]
    if not side_effect:
        return RiskLevel.LOW, 0.96, ev
    if idem == Idempotency.IDEMPOTENT:
        return (RiskLevel.LOW if verification else RiskLevel.MEDIUM), 0.88, ev
    if idem == Idempotency.CONDITIONAL:
        return (RiskLevel.MEDIUM if verification else RiskLevel.HIGH), 0.9, ev
    if verification and correlation:
        return RiskLevel.HIGH, 0.9, ev
    if verification:
        return RiskLevel.HIGH, 0.83, ev
    return RiskLevel.CRITICAL, 0.95, ev


def property_inference(name: str, value: str, confidence: float, evidence: list[Evidence]) -> PropertyInference:
    return PropertyInference(property=name, value=value, confidence=confidence, evidence=evidence)

