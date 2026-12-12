# Kafka guide

## Topics (18)

| # | Topic | Produced by | Consumed by | Meaning |
| --- | --- | --- | --- | --- |
| 1 | `customer-registered` | Customers | Notifications | A user signed up |
| 2 | `order-created` | Orders | Payments | A new order was placed |
| 3 | `payment-initiated` | Payments | (audit) | Mock payment started |
| 4 | `payment-completed` | Payments | Orders | Mock payment succeeded |
| 5 | `payment-failed` | Payments | Orders | Mock payment failed |
| 6 | `restaurant-order-received` | Orders | Restaurants | Restaurant must decide |
| 7 | `restaurant-order-accepted` | Restaurants | Tracking | Restaurant accepted |
| 8 | `restaurant-order-rejected` | Restaurants | Tracking | Restaurant rejected |
| 9 | `food-preparing` | Restaurants | Tracking | Cooking started |
| 10 | `food-ready` | Restaurants | Delivery | Food packed, needs pickup |
| 11 | `delivery-assigned` | Delivery | Tracking | Partner assigned |
| 12 | `delivery-location-updated` | Delivery | Tracking | Simulated GPS point |
| 13 | `order-picked-up` | Delivery | Tracking | Partner picked up |
| 14 | `order-delivered` | Delivery | Tracking, aggregator | Order delivered |
| 15 | `order-cancelled` | Orders | Tracking | Order cancelled |
| 16 | `notification-events` | Orders | Notifications | User-facing notice |
| 17 | `order-retry` | Consumers | Retry consumer | Failed event, try again |
| 18 | `order-dead-letter` | Consumers | DLQ consumer | Failed 3 times, needs a human |

Plus the aggregator output topic `order-stats`.

## Core concepts, mapped to this project

- **Broker** — a Kafka server. Compose runs 1 (or 3 with the override).
  Local verification ran 1 KRaft broker on `:9094`.
- **Topic / partition** — a topic is split into partitions (3 here). All
  events with the same key (`order_id`) go to the same partition, which
  is what keeps one order's events in order.
- **Replication** — each partition is copied to other brokers
  (RF 1 single-broker, RF 3 in the 3-broker override). One broker can
  die without losing data when RF is 3.
- **Producer** — the outbox relay, idempotent (`enable.idempotence`,
  `acks=all`, `retries=5`). The same event is never written twice to a
  partition by one producer session.
- **Consumer group** — one group per service (`foodflow-payments`,
  `foodflow-orders`, ...). Each group tracks its own offsets, so every
  service sees every event independently.
- **Offset** — a consumer's bookmark in a partition. Committed manually
  only after successful handling.
- **KRaft** — Kafka coordinates itself with an internal Raft quorum;
  no ZooKeeper process is needed.
- **Schema Registry** — schemas for `order-created` (v1/v2),
  `payment-completed`, `delivery-location-updated` live in `schemas/`.
  v2 adds optional `delivery_instructions` with a default, so v1
  consumers keep working (backward compatible).
- **Kafka Streams** — `streams/aggregator.py` (Python) and
  `streams/java/` (Java topology) aggregate delivered orders per
  restaurant into `order-stats`.

## Delivery semantics — read this carefully

Kafka alone does **not** guarantee exactly-once processing across an
external database and a topic. What this project does instead:

1. **At-least-once delivery** — the outbox relay retries until Kafka
   acknowledges; consumers commit offsets only after handling.
2. **Idempotent consumers** — every handler deduplicates on `event_id`
   and payments are unique per `order_id`, so a redelivered event is a
   no-op the second time.
3. **Result** — the *effect* is exactly-once even though the *delivery*
   is at-least-once. That distinction is the correct interview answer.

## Failure demos (safe, local)

- **Broker down:** stop the broker; place an order. The API still
  accepts it (outbox row saved). Restart the broker — the relay
  publishes the pending events. Nothing is lost.
- **Poison message:** publish a malformed event to `order-created`.
  The consumer fails it to `order-retry` (3 attempts), then to
  `order-dead-letter`. Check with the DLQ consumer / admin panel.
- **Consumer crash:** kill a consumer thread; restart it. It resumes
  from the last committed offset and replays only uncommitted events.

## Telugu lo ardam

**Topic ante enti?** Oka dabba peru. `order-created` dabba lo "kotta order" messages untayi. **Partition ante?** Dabba lo compartments — order_id ane key valla oka order messages anni oka compartment lo order ga untayi. **Consumer group ante?** Prati service ki thana peru tho oka group — prati group thana bookmark (offset) tho chaduvutundi, inkoka group ni disturb cheyadu. **Retry/DLQ ante?** Message process cheyaleka pothe 3 sarlu try chesi, tarvata "dead letter" dabba lo pedataru — akkada manishi chusi fix chestadu.
