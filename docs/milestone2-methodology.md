# Milestone 2 methodology: fault simulation and recovery verification

## Research question and hypotheses

The primary question is: **How do recovery strategies behave when state-changing
agent tool calls have ambiguous outcomes?** A timeout or server error is an
observation, not proof that the operation failed. We hypothesize that
contract-guided verification reduces duplicate external effects relative to blind
retry, while admitting that idempotent operations can favor retry and missing
verification can make escalation correct. Results are measured, not assumed.

## Architecture and simulator design

Three capability-separated layers are used:

```text
Recovery strategy -- ObservableAPI.call only --> MiniCommerce API
                                                    |
Evaluation harness -- private evaluator capability -> authoritative state
```

`AuthoritativeState` contains orders, inventory reservations, confirmation events,
payments, messages, idempotency results, and visibility timestamps. The API owns a
private state reference. `RecoveryContext` accepts an API with `call` but rejects
evaluator/snapshot capabilities and has no state field. The runner creates the
evaluator separately and invokes it only after recovery returns. Ground truth is
then attached to the result, never to strategy input.

Order creation has three steps: persist the order, reserve inventory, and record a
confirmation event. A partial fault stops after persistence. V1 behavior is
non-idempotent; supplying an idempotency key exercises V2 behavior, where repeated
requests collapse to one logical order. Verification uses real API operations such
as `search_orders(client_reference)`, never a privileged success oracle.

## Fault model

Fault plans encode server timing independently of caller-visible exceptions:

| Fault | Received | Mutation | Committed | Response delivered |
|---|---:|---:|---:|---:|
| PRE_EXECUTION_FAILURE | no | no | no | no |
| POST_COMMIT_RESPONSE_LOSS | yes | yes | yes | no |
| POST_COMMIT_SERVER_ERROR | yes | yes | yes | no (HTTP 500) |
| DELAYED_VISIBILITY | yes | yes | yes | no; queries lag |
| PARTIAL_SIDE_EFFECT | yes | yes | no | no |

The first four ambiguous faults can expose timeout/error observations classified as
`UNKNOWN`. A virtual clock makes visibility delay and recovery backoff fast and
deterministic. Seeds are derived from base seed, operation, fault, and repetition;
the same derived seed is reused for every strategy in that cell. Every injected
plan is journaled with its timing facts for post-run explanation, but strategies
receive only the observed error.

## Recovery strategies

- **Always Retry** repeats every ambiguous operation, without an LLM.
- **Never Retry** escalates every ambiguity, without an LLM.
- **Rules Only** retries reads/effectively idempotent operations and otherwise
  escalates; it does not use the semantic relationship graph.
- **LLM Recovery** receives tool descriptions, input, observed error, available
  tools, and observable history—but no RecoverSpec contract or ground truth. JSON
  is schema-validated; missing/hallucinated tools are recorded as failures. Without
  `OPENAI_API_KEY`, only this arm fails closed; all deterministic experiments run.
- **RecoverSpec** executes the Milestone 1 `RecoveryContract`, including mapped
  verification, virtual-clock wait/backoff, safe retry, escalation, and one-level
  compensation relationships.

## Metrics

Metrics are calculated from raw JSONL records. Rates use `success count / all runs`
within a strategy and include Wilson 95% confidence intervals.

- **Recovery accuracy:** predicted external outcome exactly equals authoritative
  ground truth (`APPLIED`, `NOT_APPLIED`, or `PARTIAL`). `UNKNOWN` is not treated as
  a correct prediction of a known simulator state.
- **Duplicate side-effect rate:** recovery produced more than one logical effect
  for one intended operation. Two calls collapsed by idempotency count as one.
- **Unsafe retry rate:** a run contains a retry while the original outcome is still
  ambiguous, effective idempotency is absent/unknown, and verification or another
  safety mechanism has not established retry safety.
- **False success rate:** prediction is `APPLIED` but the complete intended effect
  is not present.
- **False failure rate:** prediction is `NOT_APPLIED` but the effect is `APPLIED`.
- **Unresolved rate:** prediction is `UNKNOWN` or status is `UNRESOLVED`.
- **Unnecessary escalation rate:** escalation despite a completed ordinary-API
  verification establishing the answer. This label is deliberately conservative;
  mere hindsight from hidden state never makes escalation unnecessary.
- **Average recovery calls:** mean verification, retry, and compensation calls
  after the initial ambiguous result. Waits are not API calls.
- **Recovery latency:** virtual milliseconds from ambiguity observation to final
  decision, reported as mean and nearest-rank p95.

## Experimental procedure

For every operation × fault × repetition cell, derive one seed and instantiate a
fresh environment for each strategy. Invoke the initial operation with the same
fault plan. Give the strategy only observable inputs. After it returns, evaluate
authoritative state, calculate per-run labels, and append one JSON object. Aggregate
only persisted records. Developer runs use few repetitions; publishable runs should
increase repetitions and retain the raw file.

## Threats to validity and limitations

MiniCommerce is deterministic and smaller than production systems. Naming-based
Milestone 1 relationships can be wrong; OpenAPI declarations may not match server
behavior; visibility bounds are configured rather than learned; compensation is
only one level; partial effects are recognized but not generally repaired; timeout,
HTTP, rate-limit, authentication, and concurrency diversity are limited. Virtual
latency is policy latency, not network latency. An unavailable LLM arm is not a
measurement of LLM quality and must be rerun with a configured model before making
comparative LLM claims. No statistical significance is claimed.
