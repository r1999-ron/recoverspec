# Milestone 3 methodology: multi-source recovery-contract synthesis

## Research questions and hypotheses

The primary question is which observable evidence an automated system needs to infer safe recovery semantics for state-changing agent tools. The benchmark tests, without presuming their truth: H1, that evidence beyond OpenAPI improves non-trivial synthesis; H2, that hybrid deterministic and LLM reasoning outperforms either alone; H3, that contract improvements translate to safer runtime recovery; and H4, that traces reveal correlation relationships not reliably present in schemas. A null or negative measured difference falsifies the corresponding claim on this benchmark.

## Dataset and authoritative annotation

Versioned fixtures under `datasets/` cover commerce, travel, support, cloud, and banking. Each contains an OpenAPI document, developer prose, small Python implementation excerpts, successful JSONL traces, metadata, and a separate `ground_truth.yaml`. Human-defined ground truth specifies operation type, side-effect behavior, idempotency, retry strategy, verification tool and mapping, and compensation tool and mapping. The loader makes annotations available to evaluators only. Providers receive no annotation object. Documentation, source, and traces describe ordinary behavior and never contain benchmark labels.

The 23 operations use different verbs and field vocabularies rather than a uniform CRUD template. EASY relationships share visible names; MEDIUM relationships use different terminology; HARD relationships require prose; VERY_HARD mappings are primarily revealed by implementation flow or repeated behavior. Difficulty is annotated per operation before evaluation.

## Evidence providers and inference variants

`OpenAPIEvidenceProvider`, `DocumentationEvidenceProvider`, `SourceCodeEvidenceProvider`, and `TraceEvidenceProvider` produce typed, source-referenced facts. Documentation extraction retains compact spans. Python AST analysis records deterministic request-to-persisted-field and persisted-field-to-lookup flows. It does not claim general program analysis. Trace analysis counts equal-value candidate mappings across compatible, chronologically ordered within-session calls and records the numerator, denominator, and strength. Only later calls can verify earlier calls, preventing reverse lookup-to-mutation edges from being manufactured. Deterministic facts and LLM outputs have distinct provenance.

A candidate relationship graph retains every verification and compensation field edge with source evidence, combined confidence, and per-source/relation rank. Selection is downstream. `RULES_ONLY` uses deterministic/static evidence. `LLM_ONLY` gives an optional structured semantic reasoner only the enabled evidence; without a configured model it fails closed and is marked unavailable. `HYBRID` retains deterministic results unless a semantic result has higher confidence. No prompt contains ground truth. The prompt version and hash are persisted. No per-operation post-evaluation tuning is performed.

Evidence arms are OpenAPI; OpenAPI plus documentation; OpenAPI plus source; OpenAPI plus traces; OpenAPI plus documentation plus source; OpenAPI plus documentation plus traces; and all evidence. Explicit all-minus-one arms support symmetric ablations.

## Contract metrics

Operation type, idempotency, and retry strategy use exact enum accuracy. Side effects treat `true` as positive and report precision, recall, and F1. Verification recall@k asks whether the annotated tool occurs among the first k ranked candidates for k=1,3,5. Compensation uses recall@1. Mapping accuracy requires exact equality of fully qualified source-to-target field maps. Cases annotated with no relationship are correct only when no relationship is selected. An exact-contract calibration target requires all actionable property and relationship checks to pass.

## Runtime recovery metrics

Generated contracts are executed by the existing `RecoverSpecStrategy`, `RecoveryContext`, virtual clock, journal, and seeded `FaultInjector`. A generic observable synthetic facade hides authoritative effects and exposes only calls. Each state-changing operation is tested under pre-execution failure, post-commit response loss, and delayed visibility. Truth is inspected only after recovery. Runtime metrics retain Milestone 2 definitions: exact recovery accuracy, unsafe retry, duplicate effects, false success, false failure, unresolved outcome, and unnecessary escalation. Results are also separated by fault type. Automation rate is the fraction of runs that do not escalate; automated recovery accuracy is accuracy conditional on those runs. Unsafe action rate is the fraction with an unsafe retry, duplicate effect, or false-success decision. Contract and runtime metrics are never merged.

## Ablation and difficulty analysis

The report computes treatment-minus-control deltas for OpenAPI versus each added source and all-evidence versus each all-minus-one arm. These descriptive within-fixture differences test contribution; they do not prove population-level causality. Every configuration is also grouped by domain and EASY, MEDIUM, HARD, and VERY_HARD. Outcomes are measured rather than assumed.

## Confidence and low-confidence policy

Predictions are bucketed into 0.5-0.6 through 0.9-1.0 (with a below-0.5 availability bucket), reporting mean score, empirical exact-contract accuracy, gap, and Expected Calibration Error. These scores are not described as probabilities unless empirical results support that interpretation. Threshold policies at 0.5, 0.6, 0.7, 0.8, and 0.9 replace the inferred strategy with `ESCALATE` below threshold, reporting automation, recovery accuracy, unsafe actions, and escalation.

## Reproducibility and inspection

Run `python -m agentready.benchmark.run --seed 42 --output benchmarks/results/milestone3`. The manifest stores dataset versions, UTC timestamp, seed, model and parameters, prompt version/hash, providers, strategy set, and Git revision when available. Raw contracts include ranked graphs; raw runtime rows remain JSONL-inspectable. Machine-readable and Markdown benchmark, ablation, and calibration reports are generated together.

## Limitations and threats to validity

The APIs are synthetic and small; results may not generalize to production specifications, languages, documentation quality, or traffic. Trace equality can be confounded by common low-cardinality values. AST extraction handles deliberately narrow Python patterns and ignores control/data-flow complexity. Ground-truth annotation is authoritative but currently lacks independent multi-annotator agreement. The runtime facade models ambiguous commits and visibility, not every partial distributed failure. LLM results vary by model/provider and require repeated runs for variance estimates. Test fixtures are evaluation data; if prompt examples are later introduced, development examples must live in a separate versioned partition and may not include these answers.
