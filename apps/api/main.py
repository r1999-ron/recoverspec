from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, model_validator

from agentready.analyzers.pipeline import analyze_openapi
from agentready.models.domain import APIAnalysisReport
from agentready.parsers.openapi import OpenAPIParseError

ROOT = Path(__file__).resolve().parents[2]
EXAMPLES = {"minicommerce-v1": ROOT / "examples" / "minicommerce-v1.yaml", "minicommerce-v2": ROOT / "examples" / "minicommerce-v2.yaml"}


class AnalyzeRequest(BaseModel):
    document: dict[str, Any] | str | None = None
    example: str | None = None

    @model_validator(mode="after")
    def exactly_one_source(self) -> "AnalyzeRequest":
        if (self.document is None) == (self.example is None):
            raise ValueError("Provide exactly one of document or example")
        return self


app = FastAPI(title="AgentReady API", version="0.1.0")


@app.post("/analyze/openapi", response_model=APIAnalysisReport)
def analyze(request: AnalyzeRequest) -> APIAnalysisReport:
    if request.example:
        path = EXAMPLES.get(request.example.lower())
        if not path:
            raise HTTPException(404, f"Unknown example. Available: {', '.join(EXAMPLES)}")
        document: dict[str, Any] | str = path.read_text(encoding="utf-8")
    else:
        document = request.document  # type: ignore[assignment]
    try:
        return analyze_openapi(document)
    except OpenAPIParseError as exc:
        raise HTTPException(422, str(exc)) from exc


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
