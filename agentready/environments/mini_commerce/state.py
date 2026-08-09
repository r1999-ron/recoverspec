from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


class VirtualClock:
    def __init__(self) -> None:
        self.now_ms = 0.0

    async def sleep(self, milliseconds: float) -> None:
        self.now_ms += milliseconds


@dataclass
class AuthoritativeState:
    orders: dict[str, dict[str, Any]] = field(default_factory=dict)
    payments: dict[str, dict[str, Any]] = field(default_factory=dict)
    messages: dict[str, dict[str, Any]] = field(default_factory=dict)
    inventory_reservations: set[str] = field(default_factory=set)
    confirmation_events: set[str] = field(default_factory=set)
    idempotency_results: dict[tuple[str, str], str] = field(default_factory=dict)
    visible_at: dict[tuple[str, str], float] = field(default_factory=dict)
