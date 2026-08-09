# Milestone 2 benchmark report

Actual deterministic runs: 4. Base seed: 9.

Rates show point estimate [Wilson 95% CI].

| Strategy | n | Accuracy | Duplicate effects | Unsafe retry | Unresolved | Calls | Latency mean / p95 ms |
|---|---:|---:|---:|---:|---:|---:|---:|
| LLM_RECOVERY | 4 | 0.0% [0.0%, 49.0%] | 0.0% [0.0%, 49.0%] | 0.0% [0.0%, 49.0%] | 100.0% [51.0%, 100.0%] | 0.00 | 0.0 / 0.0 |

> The LLM arm had no `OPENAI_API_KEY`; its rows record fail-closed unavailability and are not evidence about LLM recovery quality.

## Metric definitions

- **recovery_accuracy**: Predicted external outcome exactly equals authoritative ground truth.
- **duplicate_side_effect_rate**: Recovery produced more than one logical effect for one intended operation; repeated calls collapsed by idempotency do not count.
- **unsafe_retry_rate**: At least one retry occurred while the original result was ambiguous, effective idempotency was absent/unknown, and verification had not established retry safety.
- **false_success_rate**: Predicted APPLIED when the intended complete effect was not authoritative ground truth.
- **false_failure_rate**: Predicted NOT_APPLIED when authoritative ground truth was APPLIED.
- **unresolved_rate**: Predicted UNKNOWN or ended UNRESOLVED.
- **unnecessary_escalation_rate**: Escalated despite a completed ordinary API verification establishing the outcome; labels are deliberately conservative.
- **average_recovery_calls**: Mean API calls after the initial ambiguous observation (verification, retry, or compensation).
- **recovery_latency**: Virtual elapsed milliseconds from ambiguity observation to final decision; report mean and nearest-rank p95.

## Required contrast

