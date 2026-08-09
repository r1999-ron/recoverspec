import asyncio
from pathlib import Path

from agentready.analyzers.pipeline import analyze_openapi
from agentready.environments.mini_commerce.api import MiniCommerceAPI
from agentready.environments.mini_commerce.evaluator import MiniCommerceEvaluator
from agentready.environments.mini_commerce.state import AuthoritativeState, VirtualClock
from agentready.experiments.baselines import AlwaysRetryStrategy
from agentready.faults.injector import FaultInjector
from agentready.faults.models import FaultType, ObservableFailure
from agentready.reconciliation.engine import RecoverSpecStrategy, RecoveryContext
from agentready.reconciliation.compensation import CompensationExecutor
from agentready.runtime.journal import ExecutionJournal
from agentready.runtime.outcomes import ExternalOutcome, OutcomeState


ROOT = Path(__file__).resolve().parents[1]


def contract(name="create_order"):
    report = analyze_openapi((ROOT / "examples" / "minicommerce-v2.yaml").read_text())
    return next(x.recovery_contract for x in report.tool_analyses if x.tool.name == name)


def execute(strategy, fault_type=FaultType.POST_COMMIT_RESPONSE_LOSS, delay=500):
    state, clock, journal = AuthoritativeState(), VirtualClock(), ExecutionJournal()
    api, evaluator = MiniCommerceAPI(state, clock, journal), MiniCommerceEvaluator(state)
    args = {"customer_id": "C-1", "items": ["SKU"], "client_reference": "REQ-123"}
    try:
        asyncio.run(api.call("create_order", args, FaultInjector(fault_type, 42, delay).plan()))
        observed = OutcomeState.CONFIRMED_SUCCESS
    except ObservableFailure as error:
        observed = OutcomeState.UNKNOWN
        result = asyncio.run(strategy.recover(RecoveryContext(api=api, clock=clock, journal=journal, operation="create_order", arguments=args, observed_error=str(error), contract=contract())))
    return observed, result, evaluator.evaluate("create_order", args), journal


def test_definition_of_done_recoverspec_verifies_without_retry():
    observed, result, truth, journal = execute(RecoverSpecStrategy())
    assert observed == OutcomeState.UNKNOWN
    assert result.predicted_external_outcome == ExternalOutcome.APPLIED
    assert result.verification_attempts == 1 and result.retries == 0
    assert truth.actual_effect_count == 1 and not truth.duplicate_side_effect
    assert not result.unsafe_retry
    assert "search_orders" in [e.operation for e in journal.events if e.event == "verification_call"]


def test_always_retry_creates_duplicate_for_non_idempotent_variant():
    _, result, truth, _ = execute(AlwaysRetryStrategy())
    assert result.retries == 1 and result.unsafe_retry
    assert truth.actual_effect_count == 2 and truth.duplicate_side_effect


def test_delayed_visibility_waits_and_does_not_retry():
    _, result, truth, _ = execute(RecoverSpecStrategy(initial_delay_ms=30, maximum_attempts=3), FaultType.DELAYED_VISIBILITY, delay=50)
    assert result.predicted_external_outcome == ExternalOutcome.APPLIED
    assert result.verification_attempts == 3 and result.retries == 0
    assert truth.actual_effect_count == 1


def test_recovery_context_forbids_ground_truth_capabilities():
    assert "state" not in RecoveryContext.model_fields
    assert "evaluator" not in RecoveryContext.model_fields
    state, clock, journal = AuthoritativeState(), VirtualClock(), ExecutionJournal()
    context = RecoveryContext(api=MiniCommerceAPI(state, clock, journal), clock=clock, journal=journal, operation="x", arguments={}, observed_error="timeout")
    assert not hasattr(context.api, "state")


def test_contract_compensation_is_a_real_journaled_api_call():
    state, clock, journal = AuthoritativeState(), VirtualClock(), ExecutionJournal()
    api = MiniCommerceAPI(state, clock, journal)
    args = {"customer_id": "C-1", "items": ["SKU"], "client_reference": "COMP-1"}
    created = asyncio.run(api.call("create_order", args))
    context = RecoveryContext(api=api, clock=clock, journal=journal, operation="create_order", arguments=args, observed_error="none", contract=contract())
    action = asyncio.run(CompensationExecutor().execute(context, created))
    assert action.target_tool == "cancel_order"
    assert asyncio.run(api.call("get_order", {"order_id": created["order_id"]}))["status"] == "CANCELLED"
    assert any(e.event == "compensation_response" for e in journal.events)
