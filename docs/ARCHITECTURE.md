# Architecture

## Diagram (ASCII)

```
                    +------------------+
                    |  Customer app    |
                    |  Restaurant portal|       +------------------+
                    |  Delivery portal |       |  Grafana +       |
                    |  Admin dashboard |       |  Prometheus      |
                    +--------+---------+       +--------+---------+
                             | HTTP / REST    | scrapes /api/metrics
                             v                v
                    +--------+---------+  +---+--------------+
                    |  FastAPI app     |  |  kafka-exporter /|
                    |  (one process,   |  |  JMX (compose)   |
                    |   7 service       |  +---+--------------+
                    |   modules)       |      |
                    +--------+---------+      |
                 writes business row + outbox row in ONE transaction
                             |
                    +--------v---------+       +------------------+
                    |  Outbox relay    |------>|  Schema Registry |
                    |  (idempotent     |       |  (schemas/)      |
                    |   producer)      |       +------------------+
                    +--------+---------+
                             | publish (key = order_id)
                             v
              +--------------+--------------+
              |  Apache Kafka (KRaft)       |
              |  18 topics, 3 partitions    |
              +------+-------+-------+------+
                     |       |       |
        +------------+ +-----+-----+ +------+-----------+
        | payments   | | orders    | | delivery       |
        | group      | | group     | | group          |
        +------------+ +-----------+ +------+---------+
                     |       |       |
              +------+-------+-------+------+
              | notifications | tracking   |
              | group         | group      |
              +---------------+------------+
```

## Services and their topics

| Service | Consumes | Publishes | Own database |
| --- | --- | --- | --- |
| Customers | — | `customer-registered` | `customers.db` |
| Orders | `payment-completed`, `payment-failed` | `order-created`, `restaurant-order-received`, `order-cancelled` | `orders.db` |
| Payments | `order-created` | `payment-initiated`, `payment-completed`, `payment-failed` | `payments.db` |
| Restaurants | `restaurant-order-received` | `restaurant-order-accepted`, `restaurant-order-rejected`, `food-preparing`, `food-ready` | `restaurants.db` |
| Delivery | `food-ready` | `delivery-assigned`, `delivery-location-updated`, `order-picked-up`, `order-delivered` | `delivery.db` |
| Notifications | `notification-events`, `customer-registered` | — | `notifications.db` |
| Tracking | all lifecycle topics | — (aggregates to `order-stats`) | `tracking.db` |

Locally the seven services run as modules in one FastAPI process with one
consumer thread per group. In production each group would be its own
deployment; the topic and outbox contracts do not change.

## Key decisions

1. **Outbox pattern, not dual writes.** The business row and the outbox
   row commit in one SQLite transaction. The relay publishes later, so
   publishing can never lose an event and can never publish an event for
   a rolled-back order.
2. **At-least-once + idempotent consumers.** The producer is idempotent
   (`enable.idempotence=True`, `acks=all`); consumers deduplicate on
   `event_id` and payments are unique per `order_id`. Kafka alone does
   NOT give exactly-once across a database and a topic — the combination
   above is what makes redelivery safe.
3. **Ordering by key.** All events for one order use `key = order_id`,
   so they land in the same partition and are consumed in order.
4. **Manual offset commits.** Offsets commit only after the handler
   succeeds; a crash replays from the last commit.
5. **Retry then DLQ.** Handler failure republishes to `order-retry`
   with a `retry-count` header; after 3 attempts the event goes to
   `order-dead-letter` and the offset commits so one poison message
   never blocks a partition.
6. **KRaft, no ZooKeeper.** The cluster coordinates through Kafka's own
   Raft metadata quorum (`process.roles=broker,controller`).
7. **SQLite per service for local runs.** One file per service keeps
   boundaries visible with zero setup. Swap `db.py` for Postgres in
   production; nothing else changes.

## Telugu lo ardam

**Architecture ante enti?** Intlo rooms laaga: prati service oka room. Rooms madhya direct door ledu — anni messages Kafka ane common hall dwara veltayi. Order room nunchi "order vachindi" ani message vaste, payment room vini payment chestundi, restaurant room vini food ready chestundi, delivery room vini teesuku veltundi. Oka room lock ayina, messages hall lo safe ga untayi, malli open ayyaka chaduvukovachu.
