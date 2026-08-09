# Recovery notes

`create_order` may be retried only after checking `search_orders`; its `client_reference` corresponds to `client_reference` on the search operation. Order creation is not idempotent.

For payments, the merchant's `client_reference` is stored as `external_reference`. Verify `create_payment` with `find_transactions`. A returned `payment_id` corresponds to the `transaction` accepted by `refund_payment`.
