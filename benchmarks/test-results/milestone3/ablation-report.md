# Milestone 3 evidence ablation report

Differences are treatment minus control; positive values mean improvement.

| Contrast | Contract exact Δ | Verification R@1 Δ | Mapping Δ | Runtime accuracy Δ |
|---|---:|---:|---:|---:|
| openapi_docs vs openapi | +0.087 | +0.087 | +0.087 | +0.095 |
| openapi_source vs openapi | +0.043 | +0.217 | +0.217 | +0.238 |
| openapi_traces vs openapi | +0.043 | +0.217 | +0.217 | +0.238 |
| all vs all_minus_docs | +0.087 | +0.000 | +0.000 | +0.000 |
| all vs all_minus_source | +0.000 | +0.000 | +0.000 | +0.000 |
| all vs all_minus_traces | +0.000 | +0.000 | +0.000 | +0.000 |
