# RecoverSpec (package name: AgentReady)

AgentReady analyzes whether an autonomous agent can safely recover after an API
call returns an ambiguous result. It answers a narrow but consequential question:
after a timeout, reset, or server error, should the caller retry, verify, wait,
compensate, or escalate?

## Failure is not UNKNOWN

A transport failure does not prove the remote action failed. A payment request can
commit and then lose its response. Retrying it may charge twice; treating it as a
failure may also be wrong. AgentReady calls out APIs where the available tool
surface cannot distinguish these states as `UNRECOVERABLE_AMBIGUITY`.

Milestone 1 accepts OpenAPI 3.x JSON or YAML, normalizes every operation, applies
deterministic rules, discovers verification and compensation relationships, and
emits evidence-bearing recovery contracts plus an API-level readiness score. The
score is explicitly an initial heuristic, not a validated scientific measure.

Milestone 2 executes those contracts against a deterministic MiniCommerce
simulator with hidden authoritative state, timing-aware fault injection, an
observable-only recovery boundary, JSONL journals, baseline strategies, and metrics.

## Lost-response demo

```text
create_order(client_reference="REQ-123")
  -> server persists order, reserves inventory, and commits
  -> response is lost; caller observes timeout
  -> observed outcome is UNKNOWN (not failure)
  -> Milestone 1 contract selects VERIFY_BEFORE_RETRY
  -> search_orders(client_reference="REQ-123") finds ORD-101
  -> RecoverSpec accepts success and does not retry
  -> evaluator confirms exactly one order

ALWAYS_RETRY under the same seeded non-idempotent scenario calls create_order again,
creating ORD-102; the evaluator records a duplicate logical side effect.
```

Run the quick deterministic benchmark (no API key required):

```bash
python -m agentready.experiments.run --strategies always-retry,never-retry,recoverspec --repetitions 2 --seed 42
```

Add `llm` to `--strategies` to run the validated OpenAI baseline. If
`OPENAI_API_KEY` is absent, that arm records an explicit unavailable/escalated result
while deterministic arms continue. Raw results and the Markdown report are written
under `benchmarks/results/`. Exact formulas, isolation design, procedure, and threats
to validity are documented in [the Milestone 2 methodology](docs/milestone2-methodology.md).

## Architecture

The hybrid design keeps syntax and strong protocol signals deterministic. A small,
optional OpenAI adapter is reserved for genuinely ambiguous semantics. LLM output
is evidence to reconcile, not authority and not a substitute for an exposed
identifier or lookup endpoint.

See [the Milestone 1 design](docs/architecture.md) for the domain model, exact
pipeline, scoring formula, repository structure, assumptions, and research risks.

## Install and run

Python 3.12 or newer is required.

```bash
python -m venv .venv
. .venv/bin/activate            # Windows: .venv\Scripts\activate
python -m pip install -e ".[dev]"
uvicorn apps.api.main:app --reload
```

Analyze a bundled unsafe or improved API:

```bash
curl -X POST http://127.0.0.1:8000/analyze/openapi \
  -H "content-type: application/json" \
  -d '{"example":"minicommerce-v1"}'
```

Or send the document directly as a JSON object/string:

```json
{"document":{"openapi":"3.1.0","info":{"title":"Example","version":"1"},"paths":{}}}
```

The response contains `api_name`, `agent_readiness_score`, `tool_analyses`,
`critical_findings`, and `recommendations`. MiniCommerce V1 intentionally lacks
key recovery affordances; V2 adds idempotency keys, request IDs, lookup/status
operations, and compensation, and should score meaningfully higher.

## Test

```bash
pytest
```

Tests cover parsing and references, operation and idempotency classification,
relationship mappings, verification, compensation, risk, scoring, evidence, the
HTTP endpoint, and tricky POST-search/PUT/DELETE/unknown-outcome cases.

## Current limitations and roadmap

The simulator is a research test environment, not a production transaction manager.
It does not yet model authentication, rate-limit policies,
remote references, callbacks, or implementation conformance. The next research
work is a labeled corpus and controlled comparison of deterministic, LLM-only, and
hybrid inference to test H1 and H2. Neither hypothesis is currently claimed proven.

Licensed under Apache-2.0.
# Milestone 3 benchmark

Run the reproducible multi-source recovery-contract synthesis benchmark with:

```bash
python -m agentready.benchmark.run --seed 42 --output benchmarks/results/milestone3
```

The command evaluates rules-only, LLM-only (fail-closed unless `--model` is supplied), hybrid, evidence-combination, ablation, difficulty, calibration, and low-confidence threshold arms. It writes raw contracts/runtime records plus JSON and Markdown summary, ablation, and calibration reports. See [the methodology](docs/milestone3-methodology.md) for metric definitions and validity limits.
