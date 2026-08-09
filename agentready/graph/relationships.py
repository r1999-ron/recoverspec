from __future__ import annotations

import re

from agentready.models.domain import Evidence, RelationshipType, ToolDefinition, ToolRelationship

READ_WORDS = {"get", "find", "search", "list", "lookup", "status", "retrieve"}
COMP_WORDS = {"cancel", "refund", "reverse", "void", "delete", "revoke", "terminate"}
STOP = READ_WORDS | COMP_WORDS | {"create", "make", "new", "update", "set", "send", "post", "put", "patch"}
CORRELATION = {"request_id", "requestid", "client_reference", "clientreference", "correlation_id", "correlationid", "transaction_id", "transactionid", "operation_id", "operationid", "order_id", "payment_id", "message_id", "id"}


def _tokens(tool: ToolDefinition) -> set[str]:
    text = f"{tool.name} {tool.path} {' '.join(tool.tags)}"
    return {x for x in re.split(r"[^a-z0-9]+", re.sub(r"([a-z])([A-Z])", r"\1 \2", text).lower()) if x}


def _entity(tool: ToolDefinition) -> set[str]:
    return _tokens(tool) - STOP - {"api", "by"}


def _mappings(source: ToolDefinition, target: ToolDefinition, verification: bool) -> dict[str, str]:
    candidates = source.input_names | (source.output_names if not verification else set())
    common = candidates & target.input_names
    preferred = sorted(common & CORRELATION)
    values = preferred or sorted(common - {"limit", "offset", "page"})
    return {f"{source.name}.{v}": f"{target.name}.{v}" for v in values[:3]}


def discover_relationships(tools: list[ToolDefinition]) -> list[ToolRelationship]:
    result: list[ToolRelationship] = []
    for source in tools:
        source_entity = _entity(source)
        for target in tools:
            if source is target or not (source_entity & _entity(target)):
                continue
            target_tokens = _tokens(target)
            if target.method in {"GET", "HEAD"} or target_tokens & READ_WORDS:
                mappings = _mappings(source, target, True)
                if mappings:
                    result.append(ToolRelationship(source_tool=source.name, target_tool=target.name, relationship=RelationshipType.VERIFIES, mappings=mappings, confidence=0.9 if set(mappings) else 0.7, evidence=[Evidence(source="relationship_graph", value=f"shared entity: {', '.join(sorted(source_entity & _entity(target)))}"), Evidence(source="correlation_mapping", value=str(mappings))]))
            if target_tokens & COMP_WORDS:
                mappings = _mappings(source, target, False)
                if mappings:
                    result.append(ToolRelationship(source_tool=source.name, target_tool=target.name, relationship=RelationshipType.COMPENSATES, mappings=mappings, confidence=0.88, evidence=[Evidence(source="operation_name", value=target.name), Evidence(source="identifier_mapping", value=str(mappings))]))
    best: dict[tuple[str, RelationshipType], ToolRelationship] = {}
    for rel in result:
        key = (rel.source_tool, rel.relationship)
        if key not in best or rel.confidence > best[key].confidence:
            best[key] = rel
    return list(best.values())
