from __future__ import annotations

import json
from typing import Protocol

from pydantic import BaseModel, Field

from agentready.models.domain import Evidence, ToolDefinition


class SemanticInference(BaseModel):
    operation_type: str | None = None
    related_tools: list[str] = Field(default_factory=list)
    confidence: float = Field(ge=0, le=1)
    rationale: str


class SemanticAnalyzer(Protocol):
    async def infer(self, tool: ToolDefinition, candidates: list[ToolDefinition]) -> SemanticInference | None: ...


class OpenAISemanticAnalyzer:
    """Optional ambiguity resolver. Its output is evidence, never unquestioned truth."""

    def __init__(self, model: str = "gpt-5-mini") -> None:
        from openai import AsyncOpenAI
        self.client = AsyncOpenAI()
        self.model = model

    async def infer(self, tool: ToolDefinition, candidates: list[ToolDefinition]) -> SemanticInference | None:
        payload = {"tool": tool.model_dump(mode="json"), "candidate_tools": [x.model_dump(mode="json") for x in candidates]}
        response = await self.client.responses.create(model=self.model, input=[{"role": "system", "content": "Analyze only ambiguous operation type and recovery relationships. Return JSON with operation_type, related_tools, confidence, rationale. Do not invent API capabilities."}, {"role": "user", "content": json.dumps(payload)}], text={"format": {"type": "json_object"}})
        return SemanticInference.model_validate_json(response.output_text)


def semantic_evidence(inference: SemanticInference) -> Evidence:
    return Evidence(source="llm_semantic_analysis", value=inference.rationale, detail=f"confidence={inference.confidence:.2f}")

