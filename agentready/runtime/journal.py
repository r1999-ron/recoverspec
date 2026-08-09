from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class JournalEvent(BaseModel):
    sequence: int
    time_ms: float
    event: str
    operation: str | None = None
    details: dict[str, Any] = Field(default_factory=dict)


class ExecutionJournal:
    def __init__(self) -> None:
        self._events: list[JournalEvent] = []

    @property
    def events(self) -> tuple[JournalEvent, ...]:
        return tuple(self._events)

    def record(self, time_ms: float, event: str, operation: str | None = None, **details: Any) -> None:
        self._events.append(JournalEvent(sequence=len(self._events) + 1, time_ms=time_ms, event=event, operation=operation, details=details))
