from __future__ import annotations

import argparse
import asyncio
from pathlib import Path

from agentready.experiments.runner import ExperimentConfig, run_experiment
from agentready.faults.models import FaultType


def main() -> None:
    parser = argparse.ArgumentParser(description="Run deterministic MiniCommerce recovery experiments")
    parser.add_argument("--environment", default="mini-commerce", choices=["mini-commerce"])
    parser.add_argument("--strategies", default="always-retry,never-retry,recoverspec")
    parser.add_argument("--faults", default="pre-execution,post-commit-loss,post-commit-server-error,delayed-visibility")
    parser.add_argument("--operations", default="create_order,create_payment,send_confirmation")
    parser.add_argument("--repetitions", type=int, default=2)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--output", type=Path, default=Path("benchmarks/results/milestone2.jsonl"))
    args = parser.parse_args()
    aliases = {"pre-execution": FaultType.PRE_EXECUTION_FAILURE, "post-commit-loss": FaultType.POST_COMMIT_RESPONSE_LOSS, "post-commit-server-error": FaultType.POST_COMMIT_SERVER_ERROR, "delayed-visibility": FaultType.DELAYED_VISIBILITY, "partial-side-effect": FaultType.PARTIAL_SIDE_EFFECT}
    faults = [aliases[x] for x in args.faults.split(",")]
    config = ExperimentConfig(strategies=args.strategies.split(","), fault_types=faults, operations=args.operations.split(","), repetitions=args.repetitions, base_seed=args.seed, output_path=args.output, report_path=args.output.with_suffix(".md"))
    records = asyncio.run(run_experiment(config))
    print(f"Wrote {len(records)} records to {config.output_path} and report to {config.report_path}")


if __name__ == "__main__":
    main()
