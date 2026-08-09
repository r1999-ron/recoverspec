import pytest

from agentready.parsers.openapi import OpenAPIParseError, parse_openapi


def test_parses_yaml_operations_and_refs(v2_text):
    name, tools = parse_openapi(v2_text)
    create = next(t for t in tools if t.name == "create_order")
    assert name == "MiniCommerce V2"
    assert len(tools) == 10
    assert any(p.name == "Idempotency-Key" for p in create.parameters)
    assert "request_id" in create.input_names


def test_rejects_non_openapi_3():
    with pytest.raises(OpenAPIParseError):
        parse_openapi({"swagger": "2.0", "paths": {}})

