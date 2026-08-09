# Milestone 1 design

## Scope and architecture

AgentReady is a static and semantic OpenAPI analyzer, not an agent runtime. The
pipeline is:

```text
OpenAPI -> normalized ToolDefinition[] -> deterministic inferences
        -> relationship graph -> optional semantic ambiguity resolution
        -> evidence reconciliation -> RecoveryContract[]
        -> risk findings + deterministic readiness report
```

The parser owns syntax and local reference resolution. Static analyzers own HTTP,
schema, naming, and description signals. The graph is represented as typed edges
rather than requiring NetworkX at this scale. The optional OpenAI analyzer is an
ambiguity resolver; its conclusions must be reconciled as evidence and must never
invent a capability absent from the API surface. Reporting owns the deterministic
score and critical observability findings. FastAPI is only a thin delivery layer.

## Domain model

- `ToolDefinition`, `ToolParameter`, and `ToolResponse` are the normalized API.
- `Evidence` is mandatory on every `PropertyInference`, relationship, strategy,
  finding, and recovery contract.
- `ToolRelationship` is a directed `VERIFIES` or `COMPENSATES` edge with explicit
  field mappings.
- `VerificationStrategy` and `CompensationStrategy` explicitly represent absence.
- `RecoveryContract` is the executable research result for one operation.
- `ToolAnalysis` retains both the normalized input and all derived results.
- `APIAnalysisReport` contains the initial heuristic score and API-wide findings.

## Inference and reconciliation

Classification gives semantic read tokens precedence over POST, preventing
`POST /search` from becoming a write merely because of its method. Explicit
idempotency parameters take precedence over method defaults. PUT and DELETE are
classified as idempotent according to HTTP semantics, while remaining side
effecting; idempotent is not synonymous with harmless.

Relationship discovery requires a shared resource concept and a usable input
mapping. Verification after an ambiguous create cannot rely only on an ID returned
by the possibly lost response. Compensation may use an ID from a successful
response because it applies after the action is known. Weak name similarity without
a mapping does not become a recovery strategy.

Recovery rules are conservative:

1. Reads and idempotent operations: `SAFE_RETRY`.
2. Side effect + reliable verification + request correlation:
   `VERIFY_BEFORE_RETRY`.
3. Side effect + weaker lookup: `WAIT_AND_VERIFY`.
4. Non-idempotent side effect without verification: `ESCALATE`.

`COMPENSATE` is modeled as a capability rather than the default response to an
unknown outcome: compensation is unsafe until occurrence is established.

## Initial heuristic score

Only side-effecting operations are averaged. Each begins at 20 points and earns:

| Capability | Points |
|---|---:|
| Explicit HTTP idempotence | 25 |
| Conditional idempotency key | 18 |
| Request/correlation identifier | 15 |
| Reliable verification mapping | 20 |
| Compensation mapping | 10 |
| Recovery policy short of escalation | 10 |

Critical ambiguity subtracts 20. An unprotected destructive or external operation
subtracts 10 more. Values are clamped to 0–100 and averaged. A read-only API scores
100 because ambiguous duplicate side effects are outside this metric. This is an
initial deterministic heuristic, not a scientifically validated measure.

## Assumptions and risks

- Only OpenAPI 3.x and local JSON Pointer references are supported initially.
- Naming/schema analysis can produce false positives; mappings are deliberately
  conservative and confidence is exposed.
- Declared idempotency does not prove server implementation correctness.
- Authentication, rate limits, eventual-consistency windows, and status-specific
  retry policies are not yet modeled.
- The OpenAI adapter exists for unresolved semantics but is opt-in and is not used
  by the deterministic baseline or tests. A later evaluator should compare static,
  LLM-only, and hybrid arms on a labeled dataset.
- H1 and H2 motivate the structure; neither is claimed as proven.

## Repository structure

```text
agentready/
  analyzers/      deterministic pipeline and optional OpenAI resolver
  graph/          relationship discovery
  models/         Pydantic v2 domain models
  parsers/        OpenAPI normalization
  reporting/      readiness scoring
apps/api/         FastAPI entry point
examples/         MiniCommerce V1 and V2
tests/            parser, inference, graph, recovery, score, and API tests
docs/             design and scoring rationale
```

