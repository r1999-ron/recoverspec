from __future__ import annotations

import json

from pydantic import BaseModel

from agentready.evidence.base import EvidenceFact
from agentready.models.domain import RecoveryContract
from agentready.synthesis.engine import SynthesisConfig


class SemanticContracts(BaseModel):
    contracts: list[RecoveryContract]


class OpenAISynthesisReasoner:
    """Structured semantic inference over allowed evidence only; ground truth is never accepted."""
    def __init__(self, model: str) -> None:
        from openai import OpenAI
        self.client, self.model = OpenAI(), model

    def synthesize(self, dataset, facts: list[EvidenceFact], config: SynthesisConfig) -> dict[str, RecoveryContract]:
        # Facts are compact spans/static observations, avoiding whole-document prompt copies.
        payload = {"tools": [tool.model_dump(mode="json") for tool in dataset.tools], "evidence": [fact.model_dump(mode="json") for fact in facts]}
        response = self.client.responses.parse(model=config.model or self.model, input=[{"role": "system", "content": "Infer recovery contracts only from the supplied API tools and evidence facts. Rank semantic plausibility, do not invent capabilities, and preserve evidence references. Ground-truth labels are never provided."}, {"role": "user", "content": json.dumps(payload)}], text_format=SemanticContracts)
        parsed = response.output_parsed
        return {contract.tool: contract for contract in parsed.contracts} if parsed else {}
