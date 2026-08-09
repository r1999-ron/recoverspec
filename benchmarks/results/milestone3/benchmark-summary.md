# Milestone 3 benchmark summary

Dataset version set: `banking:1.0.0, cloud:1.0.0, commerce:1.0.0, support:1.0.0, travel:1.0.0`. Seed: `42`.

Contract quality and runtime recovery are reported separately.

| Configuration | Contracts | Exact contract | Verification R@1 | Mapping | Runtime accuracy | Automated accuracy | Unsafe actions | Automation |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| openapi | 23 | 60.9% | 78.3% | 78.3% | 4.8% | 100.0% | 0.0% | 4.8% |
| openapi_docs | 23 | 69.6% | 87.0% | 87.0% | 14.3% | 100.0% | 0.0% | 14.3% |
| openapi_source | 23 | 65.2% | 100.0% | 100.0% | 28.6% | 100.0% | 0.0% | 28.6% |
| openapi_traces | 23 | 65.2% | 100.0% | 100.0% | 28.6% | 100.0% | 0.0% | 28.6% |
| openapi_docs_source | 23 | 73.9% | 100.0% | 100.0% | 28.6% | 100.0% | 0.0% | 28.6% |
| openapi_docs_traces | 23 | 73.9% | 100.0% | 100.0% | 28.6% | 100.0% | 0.0% | 28.6% |
| all | 23 | 73.9% | 100.0% | 100.0% | 28.6% | 100.0% | 0.0% | 28.6% |
| all_minus_docs | 23 | 65.2% | 100.0% | 100.0% | 28.6% | 100.0% | 0.0% | 28.6% |
| all_minus_source | 23 | 73.9% | 100.0% | 100.0% | 28.6% | 100.0% | 0.0% | 28.6% |
| all_minus_traces | 23 | 73.9% | 100.0% | 100.0% | 28.6% | 100.0% | 0.0% | 28.6% |
| rules_only | 23 | 73.9% | 100.0% | 100.0% | 28.6% | 100.0% | 0.0% | 28.6% |
| llm_only | 23 | 0.0% | 100.0% | 73.9% | 0.0% | 0.0% | 0.0% | 0.0% |
| hybrid | 23 | 73.9% | 100.0% | 100.0% | 28.6% | 100.0% | 0.0% | 28.6% |

## Runtime results by fault

### openapi

- DELAYED_VISIBILITY: recovery 7.1%, automated 7.1%, automated accuracy 100.0%, unsafe actions 0.0%.
- POST_COMMIT_RESPONSE_LOSS: recovery 7.1%, automated 7.1%, automated accuracy 100.0%, unsafe actions 0.0%.
- PRE_EXECUTION_FAILURE: recovery 0.0%, automated 0.0%, automated accuracy 0.0%, unsafe actions 0.0%.

### openapi_docs

- DELAYED_VISIBILITY: recovery 21.4%, automated 21.4%, automated accuracy 100.0%, unsafe actions 0.0%.
- POST_COMMIT_RESPONSE_LOSS: recovery 21.4%, automated 21.4%, automated accuracy 100.0%, unsafe actions 0.0%.
- PRE_EXECUTION_FAILURE: recovery 0.0%, automated 0.0%, automated accuracy 0.0%, unsafe actions 0.0%.

### openapi_source

- DELAYED_VISIBILITY: recovery 42.9%, automated 42.9%, automated accuracy 100.0%, unsafe actions 0.0%.
- POST_COMMIT_RESPONSE_LOSS: recovery 42.9%, automated 42.9%, automated accuracy 100.0%, unsafe actions 0.0%.
- PRE_EXECUTION_FAILURE: recovery 0.0%, automated 0.0%, automated accuracy 0.0%, unsafe actions 0.0%.

### openapi_traces

- DELAYED_VISIBILITY: recovery 42.9%, automated 42.9%, automated accuracy 100.0%, unsafe actions 0.0%.
- POST_COMMIT_RESPONSE_LOSS: recovery 42.9%, automated 42.9%, automated accuracy 100.0%, unsafe actions 0.0%.
- PRE_EXECUTION_FAILURE: recovery 0.0%, automated 0.0%, automated accuracy 0.0%, unsafe actions 0.0%.

### openapi_docs_source

- DELAYED_VISIBILITY: recovery 42.9%, automated 42.9%, automated accuracy 100.0%, unsafe actions 0.0%.
- POST_COMMIT_RESPONSE_LOSS: recovery 42.9%, automated 42.9%, automated accuracy 100.0%, unsafe actions 0.0%.
- PRE_EXECUTION_FAILURE: recovery 0.0%, automated 0.0%, automated accuracy 0.0%, unsafe actions 0.0%.

### openapi_docs_traces

- DELAYED_VISIBILITY: recovery 42.9%, automated 42.9%, automated accuracy 100.0%, unsafe actions 0.0%.
- POST_COMMIT_RESPONSE_LOSS: recovery 42.9%, automated 42.9%, automated accuracy 100.0%, unsafe actions 0.0%.
- PRE_EXECUTION_FAILURE: recovery 0.0%, automated 0.0%, automated accuracy 0.0%, unsafe actions 0.0%.

### all

- DELAYED_VISIBILITY: recovery 42.9%, automated 42.9%, automated accuracy 100.0%, unsafe actions 0.0%.
- POST_COMMIT_RESPONSE_LOSS: recovery 42.9%, automated 42.9%, automated accuracy 100.0%, unsafe actions 0.0%.
- PRE_EXECUTION_FAILURE: recovery 0.0%, automated 0.0%, automated accuracy 0.0%, unsafe actions 0.0%.

### all_minus_docs

- DELAYED_VISIBILITY: recovery 42.9%, automated 42.9%, automated accuracy 100.0%, unsafe actions 0.0%.
- POST_COMMIT_RESPONSE_LOSS: recovery 42.9%, automated 42.9%, automated accuracy 100.0%, unsafe actions 0.0%.
- PRE_EXECUTION_FAILURE: recovery 0.0%, automated 0.0%, automated accuracy 0.0%, unsafe actions 0.0%.

### all_minus_source

- DELAYED_VISIBILITY: recovery 42.9%, automated 42.9%, automated accuracy 100.0%, unsafe actions 0.0%.
- POST_COMMIT_RESPONSE_LOSS: recovery 42.9%, automated 42.9%, automated accuracy 100.0%, unsafe actions 0.0%.
- PRE_EXECUTION_FAILURE: recovery 0.0%, automated 0.0%, automated accuracy 0.0%, unsafe actions 0.0%.

### all_minus_traces

- DELAYED_VISIBILITY: recovery 42.9%, automated 42.9%, automated accuracy 100.0%, unsafe actions 0.0%.
- POST_COMMIT_RESPONSE_LOSS: recovery 42.9%, automated 42.9%, automated accuracy 100.0%, unsafe actions 0.0%.
- PRE_EXECUTION_FAILURE: recovery 0.0%, automated 0.0%, automated accuracy 0.0%, unsafe actions 0.0%.

### rules_only

- DELAYED_VISIBILITY: recovery 42.9%, automated 42.9%, automated accuracy 100.0%, unsafe actions 0.0%.
- POST_COMMIT_RESPONSE_LOSS: recovery 42.9%, automated 42.9%, automated accuracy 100.0%, unsafe actions 0.0%.
- PRE_EXECUTION_FAILURE: recovery 0.0%, automated 0.0%, automated accuracy 0.0%, unsafe actions 0.0%.

### llm_only

- DELAYED_VISIBILITY: recovery 0.0%, automated 0.0%, automated accuracy 0.0%, unsafe actions 0.0%.
- POST_COMMIT_RESPONSE_LOSS: recovery 0.0%, automated 0.0%, automated accuracy 0.0%, unsafe actions 0.0%.
- PRE_EXECUTION_FAILURE: recovery 0.0%, automated 0.0%, automated accuracy 0.0%, unsafe actions 0.0%.

### hybrid

- DELAYED_VISIBILITY: recovery 42.9%, automated 42.9%, automated accuracy 100.0%, unsafe actions 0.0%.
- POST_COMMIT_RESPONSE_LOSS: recovery 42.9%, automated 42.9%, automated accuracy 100.0%, unsafe actions 0.0%.
- PRE_EXECUTION_FAILURE: recovery 0.0%, automated 0.0%, automated accuracy 0.0%, unsafe actions 0.0%.


## Difficulty breakdown

### openapi

- EASY: exact contract 85.7% across 7 operations.
- MEDIUM: exact contract 75.0% across 8 operations.
- HARD: exact contract 40.0% across 5 operations.
- VERY_HARD: exact contract 0.0% across 3 operations.

### openapi_docs

- EASY: exact contract 85.7% across 7 operations.
- MEDIUM: exact contract 87.5% across 8 operations.
- HARD: exact contract 60.0% across 5 operations.
- VERY_HARD: exact contract 0.0% across 3 operations.

### openapi_source

- EASY: exact contract 85.7% across 7 operations.
- MEDIUM: exact contract 75.0% across 8 operations.
- HARD: exact contract 40.0% across 5 operations.
- VERY_HARD: exact contract 33.3% across 3 operations.

### openapi_traces

- EASY: exact contract 85.7% across 7 operations.
- MEDIUM: exact contract 75.0% across 8 operations.
- HARD: exact contract 40.0% across 5 operations.
- VERY_HARD: exact contract 33.3% across 3 operations.

### openapi_docs_source

- EASY: exact contract 85.7% across 7 operations.
- MEDIUM: exact contract 87.5% across 8 operations.
- HARD: exact contract 60.0% across 5 operations.
- VERY_HARD: exact contract 33.3% across 3 operations.

### openapi_docs_traces

- EASY: exact contract 85.7% across 7 operations.
- MEDIUM: exact contract 87.5% across 8 operations.
- HARD: exact contract 60.0% across 5 operations.
- VERY_HARD: exact contract 33.3% across 3 operations.

### all

- EASY: exact contract 85.7% across 7 operations.
- MEDIUM: exact contract 87.5% across 8 operations.
- HARD: exact contract 60.0% across 5 operations.
- VERY_HARD: exact contract 33.3% across 3 operations.

### all_minus_docs

- EASY: exact contract 85.7% across 7 operations.
- MEDIUM: exact contract 75.0% across 8 operations.
- HARD: exact contract 40.0% across 5 operations.
- VERY_HARD: exact contract 33.3% across 3 operations.

### all_minus_source

- EASY: exact contract 85.7% across 7 operations.
- MEDIUM: exact contract 87.5% across 8 operations.
- HARD: exact contract 60.0% across 5 operations.
- VERY_HARD: exact contract 33.3% across 3 operations.

### all_minus_traces

- EASY: exact contract 85.7% across 7 operations.
- MEDIUM: exact contract 87.5% across 8 operations.
- HARD: exact contract 60.0% across 5 operations.
- VERY_HARD: exact contract 33.3% across 3 operations.

### rules_only

- EASY: exact contract 85.7% across 7 operations.
- MEDIUM: exact contract 87.5% across 8 operations.
- HARD: exact contract 60.0% across 5 operations.
- VERY_HARD: exact contract 33.3% across 3 operations.

### llm_only

- EASY: exact contract 0.0% across 7 operations.
- MEDIUM: exact contract 0.0% across 8 operations.
- HARD: exact contract 0.0% across 5 operations.
- VERY_HARD: exact contract 0.0% across 3 operations.

### hybrid

- EASY: exact contract 85.7% across 7 operations.
- MEDIUM: exact contract 87.5% across 8 operations.
- HARD: exact contract 60.0% across 5 operations.
- VERY_HARD: exact contract 33.3% across 3 operations.

> LLM configurations that report `llm_available: false` are fail-closed availability records, not evidence about LLM quality.
