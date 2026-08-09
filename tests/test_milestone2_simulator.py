import asyncio

import pytest

from agentready.environments.mini_commerce.api import MiniCommerceAPI
from agentready.environments.mini_commerce.evaluator import MiniCommerceEvaluator
from agentready.environments.mini_commerce.state import AuthoritativeState, VirtualClock
from agentready.faults.injector import FaultInjector
from agentready.faults.models import FaultType, ObservableFailure
from agentready.runtime.journal import ExecutionJournal


def setup_environment():
    state, clock, journal = AuthoritativeState(), VirtualClock(), ExecutionJournal()
    return MiniCommerceAPI(state, clock, journal), MiniCommerceEvaluator(state), clock, journal


def order_args():
    return {"customer_id": "C-1", "items": ["SKU-1"], "client_reference": "REQ-1"}


def test_fault_timing_and_post_commit_response_loss():
    pre = FaultInjector(FaultType.PRE_EXECUTION_FAILURE, 7).plan()
    post = FaultInjector(FaultType.POST_COMMIT_RESPONSE_LOSS, 7).plan()
    assert not pre.request_received and not pre.committed
    assert post.request_received and post.committed and not post.response_delivered
    api, evaluator, _, journal = setup_environment()
    with pytest.raises(ObservableFailure):
        asyncio.run(api.call("create_order", order_args(), post))
    truth = evaluator.evaluate("create_order", order_args())
    assert truth.actual_effect_count == 1
    assert {e.event for e in journal.events} >= {"server_receipt", "state_mutation", "commit", "fault_injection", "observed_error"}


def test_pre_execution_failure_has_no_effect():
    api, evaluator, _, _ = setup_environment()
    with pytest.raises(ObservableFailure):
        asyncio.run(api.call("create_order", order_args(), FaultInjector(FaultType.PRE_EXECUTION_FAILURE, 1).plan()))
    assert evaluator.evaluate("create_order", order_args()).actual_effect_count == 0


def test_delayed_visibility_uses_virtual_clock():
    api, _, clock, _ = setup_environment()
    fault = FaultInjector(FaultType.DELAYED_VISIBILITY, 2, visibility_delay_ms=50).plan()
    with pytest.raises(ObservableFailure):
        asyncio.run(api.call("create_order", order_args(), fault))
    assert asyncio.run(api.call("search_orders", {"client_reference": "REQ-1"})) == []
    asyncio.run(clock.sleep(50))
    assert len(asyncio.run(api.call("search_orders", {"client_reference": "REQ-1"}))) == 1


def test_partial_side_effect_is_explicit_ground_truth():
    api, evaluator, _, _ = setup_environment()
    with pytest.raises(ObservableFailure):
        asyncio.run(api.call("create_order", order_args(), FaultInjector(FaultType.PARTIAL_SIDE_EFFECT, 3).plan()))
    assert evaluator.evaluate("create_order", order_args()).outcome.value == "PARTIAL"


def test_idempotency_prevents_logical_duplicate():
    api, evaluator, _, _ = setup_environment()
    args = {**order_args(), "idempotency_key": "IDEM-1"}
    asyncio.run(api.call("create_order_v2", args))
    asyncio.run(api.call("create_order_v2", args))
    assert not evaluator.evaluate("create_order", args).duplicate_side_effect
