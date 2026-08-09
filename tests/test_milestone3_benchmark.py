import asyncio
import json
from pathlib import Path

from agentready.benchmark.contract_evaluator import evaluate_contracts, summarize_contract_rows
from agentready.benchmark.dataset import load_all
from agentready.benchmark.run import configurations, run_benchmark
from agentready.evidence.source_code import SourceCodeEvidenceProvider
from agentready.evidence.documentation import DocumentationEvidenceProvider
from agentready.evidence.traces import TraceEvidenceProvider
from agentready.benchmark.recovery_evaluator import summarize_recovery
from agentready.synthesis.engine import SynthesisConfig, SynthesisEngine


def test_all_domains_load_and_truth_is_separate_and_complete():
    datasets = load_all()
    assert {d.metadata.domain for d in datasets} == {"commerce", "travel", "support", "cloud", "banking"}
    assert sum(len(d.ground_truth) for d in datasets) >= 23
    assert all({t.name for t in d.tools} == set(d.ground_truth) for d in datasets)
    assert {truth.difficulty.value for d in datasets for truth in d.ground_truth.values()} == {"EASY", "MEDIUM", "HARD", "VERY_HARD"}
    assert all("ground_truth" not in json.dumps(d.traces) for d in datasets)


def test_source_and_trace_providers_derive_nontrivial_mapping_with_provenance():
    support = next(d for d in load_all() if d.metadata.domain == "support")
    source = SourceCodeEvidenceProvider().collect(support).facts
    traces = TraceEvidenceProvider().collect(support).facts
    assert any(f.subject_tool == "create_ticket" and f.target_tool == "search_ticket" and f.source_ref.startswith("api.py:") for f in source)
    assert any(f.source_field == "submission_key" and f.target_field == "intake_fingerprint" and f.observations == 2 for f in traces)
    assert not any(f.subject_tool == "search_ticket" and f.target_tool == "create_ticket" for f in traces)


def test_documentation_provider_distinguishes_tool_names_from_fields():
    commerce = next(d for d in load_all() if d.metadata.domain == "commerce")
    facts = DocumentationEvidenceProvider().collect(commerce).facts
    assert any(f.subject_tool == "create_payment" and f.source_field == "client_reference" and f.target_tool == "find_transactions" and f.target_field == "external_reference" for f in facts)
    assert any(f.kind.value == "COMPENSATION" and f.subject_tool == "create_payment" and f.target_tool == "refund_payment" and f.source_field == "payment_id" and f.target_field == "transaction" for f in facts)
    assert not any(f.source_field in {"create_payment", "find_transactions"} for f in facts)


def test_ablation_provider_sets_really_omit_named_source():
    configs = configurations()
    assert configs["all"].provider_names == ["openapi", "documentation", "source_code", "traces"]
    assert "documentation" not in configs["all_minus_docs"].provider_names
    assert "source_code" not in configs["all_minus_source"].provider_names
    assert "traces" not in configs["all_minus_traces"].provider_names


def test_runtime_summary_reports_automation_conditional_metrics():
    rows = [{"correct_recovery": True, "unsafe_retry": False, "duplicate_side_effect": False, "false_success": False, "false_failure": False, "unresolved": False, "unnecessary_escalation": False, "escalated": False}, {"correct_recovery": False, "unsafe_retry": False, "duplicate_side_effect": False, "false_success": False, "false_failure": False, "unresolved": True, "unnecessary_escalation": False, "escalated": True}]
    summary = summarize_recovery(rows)
    assert summary["automation_rate"] == .5
    assert summary["automated_recovery_accuracy"] == 1
    assert summary["unsafe_action_rate"] == 0


def test_ranked_graph_and_contract_metrics_are_computable():
    commerce = next(d for d in load_all() if d.metadata.domain == "commerce")
    output = SynthesisEngine().synthesize(commerce, SynthesisConfig(use_openapi=True, use_documentation=True, use_source_code=True, use_traces=True))
    assert all(candidate["rank"] >= 1 for candidate in output.graph)
    rows = evaluate_contracts(commerce, output.contracts, output.graph)
    summary = summarize_contract_rows(rows)
    assert summary["count"] == len(commerce.tools)
    assert 0 <= summary["side_effect_f1"] <= 1


def test_single_command_runner_persists_required_reports_and_raw_records():
    output = Path("benchmarks/test-results/milestone3")
    summary = asyncio.run(run_benchmark(Path("datasets"), output, seed=11))
    assert set(configurations()) <= set(summary["configurations"])
    for name in ("benchmark-summary.json", "benchmark-summary.md", "ablation-report.json", "ablation-report.md", "calibration-report.json", "calibration-report.md", "raw-generated-contracts.jsonl", "raw-runtime-results.jsonl", "run-manifest.json"):
        assert (output / name).stat().st_size > 0
    assert set(summary["confidence_thresholds"]) == {"0.5", "0.6", "0.7", "0.8", "0.9"}
