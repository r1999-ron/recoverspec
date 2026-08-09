from agentready.analyzers.static import classify_operation, detect_idempotency
from agentready.models.domain import Idempotency, OperationType, ToolDefinition, ToolParameter


def tool(name, method, path="/x", parameters=None):
    return ToolDefinition(name=name, method=method, path=path, parameters=parameters or [])


def test_post_search_is_read():
    op, _, _ = classify_operation(tool("search_orders", "POST", "/orders/search"))
    assert op == OperationType.READ


def test_delete_is_idempotent_but_side_effecting():
    item = tool("delete_order", "DELETE")
    op, _, _ = classify_operation(item)
    idem, _, _ = detect_idempotency(item, op)
    assert op == OperationType.DELETE
    assert idem == Idempotency.IDEMPOTENT


def test_put_is_idempotent_not_necessarily_safe():
    item = tool("replace_order", "PUT")
    op, _, _ = classify_operation(item)
    idem, _, _ = detect_idempotency(item, op)
    assert op == OperationType.UPDATE
    assert idem == Idempotency.IDEMPOTENT


def test_post_with_idempotency_key_is_conditional():
    item = tool("create_order", "POST", parameters=[ToolParameter(name="Idempotency-Key", location="header")])
    op, _, _ = classify_operation(item)
    idem, _, evidence = detect_idempotency(item, op)
    assert idem == Idempotency.CONDITIONAL
    assert any(e.source == "parameter" for e in evidence)

