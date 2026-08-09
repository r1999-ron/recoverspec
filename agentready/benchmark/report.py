from __future__ import annotations

import json
from pathlib import Path
from typing import Any


def write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def summary_markdown(summary: dict[str, Any]) -> str:
    lines = ["# Milestone 3 benchmark summary", "", f"Dataset version set: `{', '.join(summary['metadata']['dataset_versions'])}`. Seed: `{summary['metadata']['random_seed']}`.", "", "Contract quality and runtime recovery are reported separately.", "", "| Configuration | Contracts | Exact contract | Verification R@1 | Mapping | Runtime accuracy | Automated accuracy | Unsafe actions | Automation |", "|---|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for name, row in summary["configurations"].items():
        c, r = row["contract_metrics"], row["runtime_metrics"]
        lines.append(f"| {name} | {c['count']} | {c.get('contract_correct', 0):.1%} | {c.get('verification_tool_recall_at_1', 0):.1%} | {c.get('verification_argument_mapping_accuracy', 0):.1%} | {r['recovery_accuracy']:.1%} | {r['automated_recovery_accuracy']:.1%} | {r['unsafe_action_rate']:.1%} | {r['automation_rate']:.1%} |")
    lines += ["", "## Runtime results by fault", ""]
    for name, row in summary["configurations"].items():
        lines.append(f"### {name}")
        lines.append("")
        for fault, metrics in row["runtime_by_fault"].items():
            lines.append(f"- {fault}: recovery {metrics['recovery_accuracy']:.1%}, automated {metrics['automation_rate']:.1%}, automated accuracy {metrics['automated_recovery_accuracy']:.1%}, unsafe actions {metrics['unsafe_action_rate']:.1%}.")
        lines.append("")
    lines += ["", "## Difficulty breakdown", ""]
    for name, levels in summary["by_difficulty"].items():
        lines.append(f"### {name}")
        lines.append("")
        for level, metrics in levels.items():
            lines.append(f"- {level}: exact contract {metrics.get('contract_correct', 0):.1%} across {metrics['count']} operations.")
        lines.append("")
    lines += ["> LLM configurations that report `llm_available: false` are fail-closed availability records, not evidence about LLM quality."]
    return "\n".join(lines) + "\n"


def ablation_markdown(report: dict[str, Any]) -> str:
    lines = ["# Milestone 3 evidence ablation report", "", "Differences are treatment minus control; positive values mean improvement.", "", "| Contrast | Contract exact Δ | Verification R@1 Δ | Mapping Δ | Runtime accuracy Δ |", "|---|---:|---:|---:|---:|"]
    for row in report["contrasts"]:
        lines.append(f"| {row['treatment']} vs {row['control']} | {row['contract_correct_delta']:+.3f} | {row['verification_recall_delta']:+.3f} | {row['mapping_accuracy_delta']:+.3f} | {row['recovery_accuracy_delta']:+.3f} |")
    return "\n".join(lines) + "\n"


def calibration_markdown(report: dict[str, Any]) -> str:
    lines = ["# Milestone 3 confidence calibration report", "", report["warning"], "", f"Expected Calibration Error: `{report['expected_calibration_error']:.4f}` over {report['count']} predictions.", "", "| Confidence bucket | n | Mean predicted | Empirical accuracy | Gap |", "|---|---:|---:|---:|---:|"]
    for row in report["buckets"]:
        lines.append(f"| {row['range']} | {row['count']} | {row['mean_predicted_confidence']:.3f} | {row['empirical_accuracy']:.3f} | {row['absolute_gap']:.3f} |")
    return "\n".join(lines) + "\n"
