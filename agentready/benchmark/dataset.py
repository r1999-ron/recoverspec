from __future__ import annotations

import json
from enum import StrEnum
from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel, ConfigDict, Field

from agentready.models.domain import Idempotency, OperationType, RecoveryStrategy
from agentready.parsers.openapi import parse_openapi


class Difficulty(StrEnum):
    EASY = "EASY"
    MEDIUM = "MEDIUM"
    HARD = "HARD"
    VERY_HARD = "VERY_HARD"


class RelationshipTruth(BaseModel):
    tool: str | None = None
    mapping: dict[str, str] = Field(default_factory=dict)


class ContractTruth(BaseModel):
    tool: str
    difficulty: Difficulty
    operation_type: OperationType
    side_effect: bool
    idempotency: Idempotency
    retry_strategy: RecoveryStrategy
    verification: RelationshipTruth = Field(default_factory=RelationshipTruth)
    compensation: RelationshipTruth = Field(default_factory=RelationshipTruth)


class DatasetMetadata(BaseModel):
    name: str
    version: str
    domain: str
    description: str = ""


class BenchmarkDataset(BaseModel):
    model_config = ConfigDict(arbitrary_types_allowed=True)
    root: Path
    metadata: DatasetMetadata
    api_name: str
    tools: list[Any]
    openapi_text: str
    documentation: str = ""
    source_files: dict[str, str] = Field(default_factory=dict)
    traces: list[dict[str, Any]] = Field(default_factory=list)
    ground_truth: dict[str, ContractTruth]

def load_dataset(path: Path) -> BenchmarkDataset:
    metadata = DatasetMetadata.model_validate(yaml.safe_load((path / "metadata.yaml").read_text(encoding="utf-8")))
    openapi_text = (path / "openapi.yaml").read_text(encoding="utf-8")
    api_name, tools = parse_openapi(openapi_text)
    raw_truth = yaml.safe_load((path / "ground_truth.yaml").read_text(encoding="utf-8"))
    truth = {row["tool"]: ContractTruth.model_validate(row) for row in raw_truth["contracts"]}
    source_root = path / "source"
    sources = {str(p.relative_to(source_root)): p.read_text(encoding="utf-8") for p in source_root.rglob("*.py")} if source_root.exists() else {}
    trace_path = path / "traces.jsonl"
    traces = [json.loads(line) for line in trace_path.read_text(encoding="utf-8").splitlines() if line] if trace_path.exists() else []
    docs = (path / "docs.md").read_text(encoding="utf-8") if (path / "docs.md").exists() else ""
    return BenchmarkDataset(root=path, metadata=metadata, api_name=api_name, tools=tools, openapi_text=openapi_text, documentation=docs, source_files=sources, traces=traces, ground_truth=truth)


def load_all(root: Path = Path("datasets")) -> list[BenchmarkDataset]:
    return [load_dataset(path) for path in sorted(root.iterdir()) if path.is_dir() and (path / "metadata.yaml").exists()]
