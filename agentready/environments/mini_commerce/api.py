from __future__ import annotations

from copy import deepcopy
from typing import Any, Protocol

from agentready.environments.mini_commerce.state import AuthoritativeState, VirtualClock
from agentready.faults.models import FaultPlan, FaultType, ObservableFailure
from agentready.runtime.journal import ExecutionJournal


class ObservableAPI(Protocol):
    async def call(self, operation: str, arguments: dict[str, Any]) -> Any: ...


class MiniCommerceAPI:
    """Observable API facade. Authoritative state is deliberately not exposed."""

    def __init__(self, state: AuthoritativeState, clock: VirtualClock, journal: ExecutionJournal) -> None:
        self.__state = state
        self.clock = clock
        self.journal = journal

    async def call(self, operation: str, arguments: dict[str, Any], fault: FaultPlan | None = None) -> Any:
        now = self.clock.now_ms
        self.journal.record(now, "operation_invocation", operation, arguments=deepcopy(arguments))
        if fault and not fault.request_received:
            self.journal.record(now, "fault_injection", operation, fault=fault.fault_type, **fault.model_dump(exclude={"fault_type"}))
            self.journal.record(now, "observed_error", operation, error="timeout")
            raise ObservableFailure("request timed out")
        self.journal.record(now, "server_receipt", operation)
        result = await self._dispatch(operation, arguments, fault)
        if fault and not fault.response_delivered:
            self.journal.record(now, "fault_injection", operation, fault=fault.fault_type, **fault.model_dump(exclude={"fault_type"}))
            error = "server error after commit" if fault.fault_type == FaultType.POST_COMMIT_SERVER_ERROR else "response lost"
            self.journal.record(now, "observed_error", operation, error=error)
            raise ObservableFailure(error, status_code=500 if fault.fault_type == FaultType.POST_COMMIT_SERVER_ERROR else None)
        self.journal.record(now, "observed_response", operation, response=deepcopy(result))
        return result

    async def _dispatch(self, operation: str, args: dict[str, Any], fault: FaultPlan | None) -> Any:
        handlers = {
            "create_order": self._create_order,
            "create_order_v1": self._create_order,
            "create_order_v2": self._create_order,
            "get_order": self._get_order,
            "search_orders": self._search_orders,
            "cancel_order": self._cancel_order,
            "create_payment": self._create_payment,
            "get_payment": self._get_payment,
            "get_payment_by_request_id": self._get_payment_by_request_id,
            "search_payments": self._get_payment_by_request_id,
            "refund_payment": self._refund_payment,
            "send_confirmation": self._send_confirmation,
            "get_message_status": self._get_message_status,
        }
        if operation not in handlers:
            raise ValueError(f"Unknown MiniCommerce operation: {operation}")
        return await handlers[operation](args, fault)

    def _new_id(self, prefix: str, collection: dict[str, Any]) -> str:
        return f"{prefix}-{100 + len(collection) + 1}"

    async def _create_order(self, args: dict[str, Any], fault: FaultPlan | None) -> dict[str, Any]:
        key = args.get("idempotency_key")
        if key and ("create_order", key) in self.__state.idempotency_results:
            return deepcopy(self.__state.orders[self.__state.idempotency_results[("create_order", key)]])
        order_id = self._new_id("ORD", self.__state.orders)
        order = {"order_id": order_id, "customer_id": args["customer_id"], "items": deepcopy(args.get("items", [])), "client_reference": args.get("client_reference"), "status": "CREATED", "complete": False}
        self.journal.record(self.clock.now_ms, "state_mutation", "create_order", step="persist_order", order_id=order_id)
        self.__state.orders[order_id] = order
        if fault and fault.fault_type == FaultType.PARTIAL_SIDE_EFFECT:
            return deepcopy(order)
        self.__state.inventory_reservations.add(order_id)
        self.__state.confirmation_events.add(order_id)
        order["complete"] = True
        if key:
            self.__state.idempotency_results[("create_order", key)] = order_id
        visible_after = self.clock.now_ms + (fault.visible_after_ms if fault else 0)
        self.__state.visible_at[("orders", order_id)] = visible_after
        self.journal.record(self.clock.now_ms, "commit", "create_order", order_id=order_id, visible_after_ms=visible_after)
        return deepcopy(order)

    async def _get_order(self, args: dict[str, Any], _: FaultPlan | None) -> dict[str, Any] | None:
        order = self.__state.orders.get(args["order_id"])
        return deepcopy(order) if order and self._visible("orders", args["order_id"]) else None

    async def _search_orders(self, args: dict[str, Any], _: FaultPlan | None) -> list[dict[str, Any]]:
        return [deepcopy(v) for k, v in self.__state.orders.items() if self._visible("orders", k) and v.get("client_reference") == args.get("client_reference")]

    async def _cancel_order(self, args: dict[str, Any], _: FaultPlan | None) -> dict[str, Any]:
        order = self.__state.orders[args["order_id"]]
        order["status"] = "CANCELLED"
        self.journal.record(self.clock.now_ms, "commit", "cancel_order", order_id=args["order_id"])
        return deepcopy(order)

    async def _create_payment(self, args: dict[str, Any], fault: FaultPlan | None) -> dict[str, Any]:
        request_id, key = args.get("request_id"), args.get("idempotency_key")
        if key and ("create_payment", key) in self.__state.idempotency_results:
            return deepcopy(self.__state.payments[self.__state.idempotency_results[("create_payment", key)]])
        payment_id = self._new_id("PAY", self.__state.payments)
        payment = {"payment_id": payment_id, "order_id": args["order_id"], "amount": args["amount"], "request_id": request_id, "status": "PAID"}
        self.__state.payments[payment_id] = payment
        if key:
            self.__state.idempotency_results[("create_payment", key)] = payment_id
        self.__state.visible_at[("payments", payment_id)] = self.clock.now_ms + (fault.visible_after_ms if fault else 0)
        self.journal.record(self.clock.now_ms, "state_mutation", "create_payment", payment_id=payment_id)
        self.journal.record(self.clock.now_ms, "commit", "create_payment", payment_id=payment_id)
        return deepcopy(payment)

    async def _get_payment(self, args: dict[str, Any], _: FaultPlan | None) -> dict[str, Any] | None:
        value = self.__state.payments.get(args["payment_id"])
        return deepcopy(value) if value and self._visible("payments", args["payment_id"]) else None

    async def _get_payment_by_request_id(self, args: dict[str, Any], _: FaultPlan | None) -> dict[str, Any] | None:
        for key, value in self.__state.payments.items():
            if value.get("request_id") == args.get("request_id") and self._visible("payments", key):
                return deepcopy(value)
        return None

    async def _refund_payment(self, args: dict[str, Any], _: FaultPlan | None) -> dict[str, Any]:
        value = self.__state.payments[args["payment_id"]]
        value["status"] = "REFUNDED"
        self.journal.record(self.clock.now_ms, "commit", "refund_payment", payment_id=args["payment_id"])
        return deepcopy(value)

    async def _send_confirmation(self, args: dict[str, Any], fault: FaultPlan | None) -> dict[str, Any]:
        message_id = self._new_id("MSG", self.__state.messages)
        value = {"message_id": message_id, "order_id": args["order_id"], "request_id": args.get("request_id"), "status": "SENT"}
        self.__state.messages[message_id] = value
        self.__state.visible_at[("messages", message_id)] = self.clock.now_ms + (fault.visible_after_ms if fault else 0)
        self.journal.record(self.clock.now_ms, "state_mutation", "send_confirmation", message_id=message_id)
        self.journal.record(self.clock.now_ms, "commit", "send_confirmation", message_id=message_id)
        return deepcopy(value)

    async def _get_message_status(self, args: dict[str, Any], _: FaultPlan | None) -> dict[str, Any] | None:
        for key, value in self.__state.messages.items():
            matches = value.get("request_id") == args.get("request_id") if args.get("request_id") else key == args.get("message_id")
            if matches and self._visible("messages", key):
                return deepcopy(value)
        return None

    def _visible(self, collection: str, item_id: str) -> bool:
        return self.clock.now_ms >= self.__state.visible_at.get((collection, item_id), 0)
