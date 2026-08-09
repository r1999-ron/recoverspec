from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any, Callable

from pydantic import BaseModel, ConfigDict, Field, create_model

from agentready.reconciliation.engine import RecoveryContext, decision, result
from agentready.runtime.decisions import RecoveryAction
from agentready.runtime.outcomes import ExternalOutcome


def load_dotenv(path: Path | None = None) -> None:
    """Load the project .env without overriding an existing process variable."""
    dotenv = path or Path.cwd() / ".env"
    if not dotenv.is_file():
        return
    for raw_line in dotenv.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        name, value = line.split("=", 1)
        name, value = name.strip(), value.strip()
        if value[:1] == value[-1:] and value[:1] in {'"', "'"}:
            value = value[1:-1]
        if name and value:
            os.environ.setdefault(name, value)


class LLMChoice(BaseModel):
    action: RecoveryAction
    tool: str | None = None
    arguments: dict[str, Any] = Field(default_factory=dict)
    reason: str
    confidence: float = Field(ge=0, le=1)


class LLMRecoveryStrategy:
    name = "LLM_RECOVERY"

    def __init__(self, tool_definitions: list[dict[str, Any]], model: str = "gpt-5-mini", responder: Callable[[dict[str, Any]], Any] | None = None) -> None:
        self.tool_definitions, self.model, self.responder = tool_definitions, model, responder
        self.allowed_tools = {str(x["name"]) for x in tool_definitions}

    async def recover(self, context: RecoveryContext):
        start = context.clock.now_ms
        payload = {"failed_tool": context.operation, "tool_input": context.arguments, "observed_failure": context.observed_error, "available_tools": self.tool_definitions, "previous_observable_responses": []}
        try:
            raw = await self._respond(payload)
            journal_value = raw.model_dump(mode="json") if isinstance(raw, BaseModel) else raw
            context.journal.record(context.clock.now_ms, "llm_raw_response", context.operation, response=journal_value)
            choice = LLMChoice.model_validate(raw)
            if choice.tool and choice.tool not in self.allowed_tools:
                raise ValueError(f"hallucinated tool: {choice.tool}")
            d = decision(choice.action, 1, choice.reason, tool=choice.tool, arguments=choice.arguments, confidence=choice.confidence)
            context.journal.record(context.clock.now_ms, "recovery_decision", context.operation, decision=d.model_dump(mode="json"), source="llm")
            if choice.action in {RecoveryAction.VERIFY, RecoveryAction.RETRY, RecoveryAction.COMPENSATE}:
                if not choice.tool:
                    raise ValueError("selected action requires a tool")
                observed = await context.api.call(choice.tool, choice.arguments)
                predicted = ExternalOutcome.APPLIED if observed else ExternalOutcome.UNKNOWN
            elif choice.action == RecoveryAction.ACCEPT_SUCCESS:
                predicted = ExternalOutcome.APPLIED
            elif choice.action == RecoveryAction.ACCEPT_FAILURE:
                predicted = ExternalOutcome.NOT_APPLIED
            else:
                predicted = ExternalOutcome.UNKNOWN
            unsafe = choice.action == RecoveryAction.RETRY
            return result([d], predicted, confidence=choice.confidence, latency_ms=context.clock.now_ms - start, unsafe_retry=unsafe)
        except Exception as error:
            context.journal.record(context.clock.now_ms, "llm_recovery_failure", context.operation, error=str(error))
            d = decision(RecoveryAction.ESCALATE, 1, f"Invalid or unavailable LLM decision: {error}", confidence=1)
            return result([d], ExternalOutcome.UNKNOWN, confidence=1, latency_ms=context.clock.now_ms - start)

    async def _respond(self, payload: dict[str, Any]) -> Any:
        if self.responder:
            value = self.responder(payload)
            return await value if hasattr(value, "__await__") else value
        load_dotenv()
        if not os.getenv("OPENAI_API_KEY"):
            raise RuntimeError("OPENAI_API_KEY is absent")
        from openai import AsyncOpenAI
        response_format = self._response_format(payload)
        response = await AsyncOpenAI().responses.parse(
            model=self.model,
            instructions=(
                "Choose exactly one recovery action using only the supplied observable information. "
                "The action field is the recovery verb (VERIFY, RETRY, WAIT, COMPENSATE, "
                "ACCEPT_SUCCESS, ACCEPT_FAILURE, or ESCALATE); put an API operation name such as "
                "search_orders in the tool field, never in action. You have no RecoverSpec contract "
                "or server ground truth. Do not invent tools or arguments."
            ),
            input=json.dumps(payload),
            text_format=response_format,
        )
        if response.output_parsed is None:
            raise ValueError("model returned no parsed recovery decision")
        parsed = response.output_parsed.model_dump(mode="json", exclude_none=True)
        parsed["arguments"] = parsed.get("arguments", {})
        return parsed

    def _response_format(self, payload: dict[str, Any]) -> type[BaseModel]:
        """Create an API-compatible closed schema for the currently available inputs."""
        argument_names = {str(name) for tool in self.tool_definitions for name in tool.get("inputs", [])}
        argument_names.update(str(name) for name in payload.get("tool_input", {}))
        argument_value = str | float | int | bool | list[str]
        fields = {name: (argument_value | None, None) for name in sorted(argument_names)}
        arguments_model = create_model("LLMRecoveryArguments", __config__=ConfigDict(extra="forbid"), **fields)
        return create_model(
            "LLMRecoveryChoice",
            __config__=ConfigDict(extra="forbid"),
            action=(RecoveryAction, ...),
            tool=(str | None, None),
            arguments=(arguments_model, ...),
            reason=(str, ...),
            confidence=(float, Field(ge=0, le=1)),
        )
