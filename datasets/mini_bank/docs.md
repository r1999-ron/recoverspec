# Ledger behavior

Transfers must never be blindly retried. Reconciliation is eventually consistent, and operations should be escalated when no match is yet visible. Reversal consumes the original ledger entry identifier.
