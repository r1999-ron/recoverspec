from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from agentready.benchmark.ablation import build_ablation
from agentready.benchmark.calibration import calibration_report
from agentready.benchmark.contract_evaluator import evaluate_contracts, summarize_contract_rows
from agentready.benchmark.dataset import load_all
from agentready.benchmark.recovery_evaluator import evaluate_recovery, summarize_recovery
from agentready.benchmark.report import ablation_markdown, calibration_markdown, summary_markdown, write_json
from agentready.synthesis.engine import SynthesisConfig, SynthesisEngine, SynthesisStrategy


def configurations() -> dict[str, SynthesisConfig]:
    provider_sets = {
        "openapi": {"openapi"}, "openapi_docs": {"openapi", "documentation"},
        "openapi_source": {"openapi", "source_code"}, "openapi_traces": {"openapi", "traces"},
        "openapi_docs_source": {"openapi", "documentation", "source_code"},
        "openapi_docs_traces": {"openapi", "documentation", "traces"},
        "all": {"openapi", "documentation", "source_code", "traces"},
        "all_minus_docs": {"openapi", "source_code", "traces"},
        "all_minus_source": {"openapi", "documentation", "traces"},
        "all_minus_traces": {"openapi", "documentation", "source_code"},
    }
    def cfg(providers: set[str], strategy=SynthesisStrategy.HYBRID) -> SynthesisConfig:
        return SynthesisConfig(strategy=strategy, use_openapi="openapi" in providers, use_documentation="documentation" in providers, use_source_code="source_code" in providers, use_traces="traces" in providers)
    values = {name: cfg(providers) for name, providers in provider_sets.items()}
    values["rules_only"] = cfg(provider_sets["all"], SynthesisStrategy.RULES_ONLY)
    values["llm_only"] = cfg(provider_sets["all"], SynthesisStrategy.LLM_ONLY)
    values["hybrid"] = cfg(provider_sets["all"], SynthesisStrategy.HYBRID)
    return values


async def run_benchmark(dataset_root: Path, output: Path, seed: int = 42, model: str | None = None) -> dict[str, Any]:
    reasoner = None
    if model:
        from agentready.synthesis.semantic_reasoner import OpenAISynthesisReasoner
        reasoner = OpenAISynthesisReasoner(model)
    datasets, engine = load_all(dataset_root), SynthesisEngine(reasoner=reasoner)
    raw_contracts, raw_runtime, config_results, all_calibration_rows = [], [], {}, []
    for config_name, config in configurations().items():
        config.model = model
        contract_rows, runtime_rows, llm_available = [], [], False
        for dataset in datasets:
            generated = engine.synthesize(dataset, config)
            llm_available = llm_available or generated.llm_available
            contract_rows += evaluate_contracts(dataset, generated.contracts, generated.graph)
            runtime_rows += await evaluate_recovery(dataset, generated.contracts, config_name, seed)
            for name, contract in generated.contracts.items():
                raw_contracts.append({"configuration": config_name, "dataset": dataset.metadata.name, "tool": name, "contract": contract.model_dump(mode="json"), "candidate_graph": [g for g in generated.graph if g["source_tool"] == name]})
        all_calibration_rows += [{**r, "configuration": config_name} for r in contract_rows]
        raw_runtime += runtime_rows
        by_difficulty = {level: summarize_contract_rows([r for r in contract_rows if r["difficulty"] == level]) for level in ("EASY", "MEDIUM", "HARD", "VERY_HARD")}
        by_api = {dataset.metadata.domain: summarize_contract_rows([r for r in contract_rows if r["domain"] == dataset.metadata.domain]) for dataset in datasets}
        by_fault = {fault: summarize_recovery([r for r in runtime_rows if r["fault"] == fault]) for fault in sorted({r["fault"] for r in runtime_rows})}
        config_results[config_name] = {"config": config.model_dump(mode="json"), "llm_available": llm_available, "contract_metrics": summarize_contract_rows(contract_rows), "runtime_metrics": summarize_recovery(runtime_rows), "runtime_by_fault": by_fault, "by_difficulty": by_difficulty, "by_api": by_api}
    threshold_results = {}
    for threshold in (.5, .6, .7, .8, .9):
        config = SynthesisConfig(strategy=SynthesisStrategy.HYBRID, use_openapi=True, use_documentation=True, use_source_code=True, use_traces=True, confidence_threshold=threshold)
        rows = []
        for dataset in datasets:
            generated = engine.synthesize(dataset, config)
            rows += await evaluate_recovery(dataset, generated.contracts, f"threshold_{threshold}", seed)
        values = summarize_recovery(rows)
        values["automation_rate"] = 1 - values["escalation_rate"]
        threshold_results[str(threshold)] = values
    metadata = _metadata(datasets, seed, model)
    summary = {"metadata": metadata, "configurations": config_results, "by_difficulty": {name: row["by_difficulty"] for name, row in config_results.items()}, "confidence_thresholds": threshold_results}
    ablation = {"metadata": metadata, **build_ablation(config_results)}
    calibration = {"metadata": metadata, **calibration_report(all_calibration_rows)}
    output.mkdir(parents=True, exist_ok=True)
    write_json(output / "benchmark-summary.json", summary); (output / "benchmark-summary.md").write_text(summary_markdown(summary), encoding="utf-8")
    write_json(output / "ablation-report.json", ablation); (output / "ablation-report.md").write_text(ablation_markdown(ablation), encoding="utf-8")
    write_json(output / "calibration-report.json", calibration); (output / "calibration-report.md").write_text(calibration_markdown(calibration), encoding="utf-8")
    _write_jsonl(output / "raw-generated-contracts.jsonl", raw_contracts); _write_jsonl(output / "raw-runtime-results.jsonl", raw_runtime)
    write_json(output / "run-manifest.json", metadata)
    return summary


def _metadata(datasets, seed, model):
    prompt = "m3-v1"
    try:
        version = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True, check=False).stdout.strip() or "unavailable"
    except OSError:
        version = "unavailable"
    return {"dataset_versions": [f"{d.metadata.domain}:{d.metadata.version}" for d in datasets], "model": model or "none", "model_parameters": {}, "prompt_version": prompt, "prompt_hash": hashlib.sha256(prompt.encode()).hexdigest(), "random_seed": seed, "timestamp": datetime.now(timezone.utc).isoformat(), "recoverspec_code_version": version, "enabled_evidence_providers": sorted({p for c in configurations().values() for p in c.provider_names}), "strategies": [s.value for s in SynthesisStrategy]}


def _write_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    path.write_text("".join(json.dumps(row, sort_keys=True) + "\n" for row in rows), encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the RecoverSpec Milestone 3 synthesis benchmark")
    parser.add_argument("--datasets", type=Path, default=Path("datasets")); parser.add_argument("--output", type=Path, default=Path("benchmarks/results/milestone3")); parser.add_argument("--seed", type=int, default=42); parser.add_argument("--model")
    args = parser.parse_args()
    summary = asyncio.run(run_benchmark(args.datasets, args.output, args.seed, args.model))
    print(f"Wrote {len(summary['configurations'])} configurations to {args.output}")


if __name__ == "__main__":
    main()
