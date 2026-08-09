# Milestone 2 benchmark report

Actual deterministic runs: 960. Base seed: 42.

Rates show point estimate [Wilson 95% CI].

| Strategy | n | Accuracy | Duplicate effects | Unsafe retry | Unresolved | Calls | Latency mean / p95 ms |
|---|---:|---:|---:|---:|---:|---:|---:|
| ALWAYS_RETRY | 240 | 100.0% [98.4%, 100.0%] | 75.0% [69.2%, 80.1%] | 100.0% [98.4%, 100.0%] | 0.0% [0.0%, 1.6%] | 1.00 | 0.0 / 0.0 |
| LLM_RECOVERY | 240 | 50.8% [44.5%, 57.1%] | 0.0% [0.0%, 1.6%] | 0.8% [0.2%, 3.0%] | 49.2% [42.9%, 55.5%] | 1.00 | 0.0 / 0.0 |
| NEVER_RETRY | 240 | 0.0% [0.0%, 1.6%] | 0.0% [0.0%, 1.6%] | 0.0% [0.0%, 1.6%] | 100.0% [98.4%, 100.0%] | 0.00 | 0.0 / 0.0 |
| RECOVERSPEC | 240 | 75.0% [69.2%, 80.1%] | 0.0% [0.0%, 1.6%] | 0.0% [0.0%, 1.6%] | 25.0% [19.9%, 30.8%] | 2.00 | 30.0 / 60.0 |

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

- ALWAYS_RETRY: predicted `APPLIED`, actual effects `2`, duplicate `true`, unsafe retry `true`.
- RECOVERSPEC: predicted `APPLIED`, actual effects `1`, duplicate `false`, unsafe retry `false`.
