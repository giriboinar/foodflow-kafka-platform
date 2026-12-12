# Order lifecycle

## States

```
PLACED → PAYMENT_CONFIRMED → ACCEPTED → PREPARING → READY
  → ASSIGNED → PICKED_UP → DELIVERED
```

Branches: `PLACED → CANCELLED` (payment failed or customer cancels),
`PAYMENT_CONFIRMED → CANCELLED` (customer cancels),
`PAYMENT_CONFIRMED → REJECTED` (restaurant rejects).
`DELIVERED`, `REJECTED`, `CANCELLED` are terminal — no transitions out.

## Step by step (who does what, which event)

| Step | Actor | Action | Event published |
| --- | --- | --- | --- |
| 1 | Customer | Places order (API) | `order-created` |
| 2 | Payments | Mock payment runs | `payment-initiated`, then `payment-completed` / `payment-failed` |
| 3 | Orders | On payment-completed | `restaurant-order-received` + `notification-events` |
| 4 | Restaurant | Accept / Reject | `restaurant-order-accepted` / `restaurant-order-rejected` |
| 5 | Restaurant | Start cooking | `food-preparing` |
| 6 | Restaurant | Mark ready | `food-ready` |
| 7 | Delivery | First available partner assigned | `delivery-assigned` |
| 8 | Partner | Location updates (simulated) | `delivery-location-updated` |
| 9 | Partner | Pickup | `order-picked-up` |
| 10 | Partner | Deliver | `order-delivered` |

## Rules enforced by the state machine

- An illegal transition (e.g. PLACED → DELIVERED) is rejected with
  HTTP 409 and the order is unchanged. The transition table lives in
  `backend/foodflow/config.py` (`ORDER_TRANSITIONS`).
- Cancel is allowed only from PLACED and PAYMENT_CONFIRMED.
- A restaurant may only move orders to PREPARING and READY.
- Every transition writes the order row and its outbox event in the
  same transaction — the event and the state can never disagree.

## Cancellation & refunds

Cancellation before acceptance is free in this demo. A rejected or
payment-failed order ends as REJECTED/CANCELLED and the mock payment
is never captured (the mock provider only records the attempt).
Refunds are out of scope for the mock provider and are stated as such
in the UI.

## Telugu lo ardam

**Lifecycle ante enti?** Order puttina nunchi deliver ayye varaku journey. Prati step ki oka peru untundi (PLACED, PREPARING, READY...). Step skip cheyalemu — PLACED nunchi direct DELIVERED ki vellalem. Cancel kuda konni steps lo matrame cheyochu. Ee rules anni code lo state machine lo untayi.
