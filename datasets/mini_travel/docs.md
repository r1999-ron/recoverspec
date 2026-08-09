# Agent integration

Airline settlement is eventually consistent. The `traveler_token` supplied to `book_flight` is called `passenger_reference` by `search_booking`; use that search before repeating a booking. The booking response's `booking_id` is the same value downstream systems call `record_locator`, including `cancel_flight`.

Hotel reservations accept a provider-deduplicated `stay_key`, so repeating the same request is conditionally idempotent.
