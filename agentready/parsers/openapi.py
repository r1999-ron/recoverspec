from __future__ import annotations

from copy import deepcopy
from typing import Any

import yaml

from agentready.models.domain import ToolDefinition, ToolParameter, ToolResponse

HTTP_METHODS = {"get", "post", "put", "patch", "delete", "options", "head", "trace"}


class OpenAPIParseError(ValueError):
    pass


def _load(document: dict[str, Any] | str) -> dict[str, Any]:
    if isinstance(document, dict):
        return deepcopy(document)
    try:
        loaded = yaml.safe_load(document)
    except yaml.YAMLError as exc:
        raise OpenAPIParseError(f"Invalid JSON/YAML: {exc}") from exc
    if not isinstance(loaded, dict):
        raise OpenAPIParseError("OpenAPI document must be an object")
    return loaded


def _resolve(schema: Any, root: dict[str, Any], seen: frozenset[str] = frozenset()) -> Any:
    if not isinstance(schema, dict):
        return schema
    if "$ref" in schema:
        ref = schema["$ref"]
        if not isinstance(ref, str) or not ref.startswith("#/") or ref in seen:
            return schema
        node: Any = root
        try:
            for part in ref[2:].split("/"):
                node = node[part.replace("~1", "/").replace("~0", "~")]
        except (KeyError, TypeError):
            return schema
        return _resolve(node, root, seen | {ref})
    result = {k: _resolve(v, root, seen) for k, v in schema.items()}
    if "allOf" in result:
        merged: dict[str, Any] = {"type": "object", "properties": {}, "required": []}
        for item in result.pop("allOf"):
            if isinstance(item, dict):
                merged["properties"].update(item.get("properties", {}))
                merged["required"].extend(item.get("required", []))
        merged.update(result)
        return merged
    return result


def _content_schema(container: dict[str, Any], root: dict[str, Any]) -> dict[str, Any] | None:
    content = container.get("content", {})
    if not isinstance(content, dict):
        return None
    media = content.get("application/json") or next(iter(content.values()), None)
    if isinstance(media, dict) and isinstance(media.get("schema"), dict):
        return _resolve(media["schema"], root)
    return None


def parse_openapi(document: dict[str, Any] | str) -> tuple[str, list[ToolDefinition]]:
    spec = _load(document)
    if not str(spec.get("openapi", "")).startswith("3."):
        raise OpenAPIParseError("Only OpenAPI 3.x documents are supported")
    paths = spec.get("paths")
    if not isinstance(paths, dict):
        raise OpenAPIParseError("OpenAPI document has no paths object")
    tools: list[ToolDefinition] = []
    for path, path_item in paths.items():
        if not isinstance(path_item, dict):
            continue
        shared = path_item.get("parameters", [])
        for method, operation in path_item.items():
            if method.lower() not in HTTP_METHODS or not isinstance(operation, dict):
                continue
            params: list[ToolParameter] = []
            for raw in [*shared, *operation.get("parameters", [])]:
                raw = _resolve(raw, spec)
                if isinstance(raw, dict) and raw.get("name"):
                    params.append(ToolParameter(name=str(raw["name"]), location=str(raw.get("in", "unknown")), required=bool(raw.get("required")), schema=_resolve(raw.get("schema", {}), spec), description=raw.get("description")))
            responses: list[ToolResponse] = []
            for status, raw_response in operation.get("responses", {}).items():
                raw_response = _resolve(raw_response, spec)
                if isinstance(raw_response, dict):
                    responses.append(ToolResponse(status_code=str(status), description=str(raw_response.get("description", "")), schema=_content_schema(raw_response, spec)))
            op_id = operation.get("operationId") or f"{method.lower()}_{str(path).strip('/').replace('/', '_').replace('{', '').replace('}', '') or 'root'}"
            tools.append(ToolDefinition(name=str(op_id), method=method.upper(), path=str(path), summary=str(operation.get("summary", "")), description=str(operation.get("description", "")), tags=[str(x) for x in operation.get("tags", [])], parameters=params, request_schema=_content_schema(operation.get("requestBody", {}), spec), responses=responses, extensions={k: v for k, v in operation.items() if k.startswith("x-")}))
    return str(spec.get("info", {}).get("title", "Unnamed API")), tools

