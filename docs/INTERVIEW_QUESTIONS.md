# Interview questions (DevOps, ~4 years)

Use these after running the project — every answer is demonstrable in
this codebase.

## Kafka fundamentals

1. **What is a Kafka topic, partition, and offset?**
   A topic is a named log; partitions split it for parallelism; an
   offset is a consumer's position in a partition. Demo: 3 partitions
   per topic, `kafka-consumer-groups.sh --describe` shows offsets/lag.
2. **Why does key-based partitioning matter?**
   Same key → same partition → order preserved. FoodFlow keys every
   order event by `order_id`, so one order's events never reorder.
3. **What is a consumer group?**
   A named set of consumers sharing work; each partition goes to one
   member, and each group tracks its own offsets. Seven groups here —
   one per service.
4. **KRaft vs ZooKeeper?**
   KRaft removes ZooKeeper: Kafka's own Raft quorum stores metadata.
   This project uses `process.roles=broker,controller` throughout.
5. **What happens when a broker dies with RF=1 vs RF=3?**
   RF=1: partitions on that broker are unavailable until it returns.
   RF=3: a replica becomes leader; producers/consumers continue.
6. **At-least-once, at-most-once, exactly-once — which does Kafka give?**
   Kafka's wire delivery is at-least-once by default; exactly-once
   *effects* need idempotent producers + idempotent consumers (this
   project) or transactions. Kafka alone does not give exactly-once
   across a database and a topic.
7. **How do you handle a poison message?**
   Retry topic with a counter header, then a dead-letter topic, and
   commit the offset so the partition is not blocked. See
   `consumer.py` (`RetryRouter`).
8. **What is consumer lag and why does it matter?**
   `log-end-offset - committed-offset`: how far behind a group is.
   Growing lag means the group is down or slower than production.
   Check with `scripts/check-lag.sh`.
9. **How does schema evolution work?**
   Registry + compatibility rules. v2 of `order-created` adds an
   optional field with a default — old consumers ignore it (backward
   compatible). Breaking changes (renaming/removing required fields)
   are not.
10. **What is Kafka Streams / ksqlDB used for here?**
    Stateful stream processing: the aggregator reads
    `order-delivered` and maintains per-restaurant counts/revenue in
    `order-stats` (Python job + Java topology in `streams/`).

## Reliability & architecture

11. **What is the outbox pattern and why not write to Kafka directly?**
    Writing the DB row and publishing in two steps can lose or
    duplicate events on crash. The outbox writes both rows in one
    transaction; a relay publishes later. No 2-phase commit needed.
12. **How do you make publishing idempotent?**
    `enable.idempotence=True`, `acks=all`, plus `event_id`
    deduplication and a unique payment per order on the consumer side.
13. **How do you deploy consumers for scale?**
    More partitions + more consumer instances in the group (max useful
    instances = partition count); monitor lag; keep handlers fast and
    stateless where possible.
14. **How do you do a zero-downtime broker upgrade?**
    Rolling restart: one broker at a time, wait for ISR recovery and
    under-replicated partitions = 0 before the next.
15. **How do you size partitions?**
    Throughput target ÷ per-partition throughput, plus headroom, and
    enough partitions for the consumer parallelism you want. Changing
    partition count later re-keys ordering — plan early.
16. **What metrics do you alert on?**
    Under-replicated partitions, offline partitions, consumer lag,
    request latency, DLQ growth, outbox pending age. This project
    exposes order/pending/DLQ counters at `/api/metrics`.
17. **How do you debug "order stuck at PLACED"?**
    Check consumers running → broker reachable → outbox pending rows
    → consumer group lag → backend log for handler errors → DLQ.
18. **What is the difference between a queue and a log?**
    A queue deletes on consume; a log (Kafka) retains and replays.
    Multiple groups read the same events independently — that is why
    seven services can all react to one order.
19. **How do you secure Kafka?**
    TLS + SASL auth, ACLs per principal, no public listeners, secrets
    via a manager — none of which this local demo enables; say so
    honestly in an interview.
20. **What would you change for real production?**
    Managed Kafka or a 3-broker cluster, Postgres per service,
    separate consumer deployments, Schema Registry with compatibility
    enforced in CI, TLS/SASL, tiered storage, and real payment +
    real GPS providers behind the same event contracts.

## Python / backend / DevOps

21. **Why manual offset commits instead of auto-commit?**
    Auto-commit can commit before handling finishes; a crash then
    loses the message. Manual commit after success = at-least-once.
22. **How are passwords stored?**
    PBKDF2-HMAC-SHA256, random 16-byte salt per user, 200k
    iterations; sessions are random tokens with expiry. Never
    plaintext.
23. **How do you test event-driven code without a broker?**
    Fake producers/consumers and direct handler calls (see
    `tests/unit/test_outbox_retry.py` and `test_api_flow.py`), plus
    one live-broker test for the real path.
24. **What does the CI workflow check?**
    Unit tests, YAML/JSON validation, Python syntax — no broker
    needed. The live test is manual, against a real broker.
25. **How would you run this on Kubernetes?**
    One Deployment per consumer group + the API, a StatefulSet for
    Kafka (or managed Kafka), ConfigMaps for bootstrap servers,
    HPA on consumer lag (KEDA), Prometheus scraping `/api/metrics`.
26. **Explain the order state machine in one minute.**
    PLACED → PAYMENT_CONFIRMED → ACCEPTED → PREPARING → READY →
    ASSIGNED → PICKED_UP → DELIVERED, with cancel/reject branches;
    illegal transitions return 409; every transition is one Kafka
    event.
27. **What is the retry budget and why 3?**
    Enough to ride out transient failures (broker blip, brief
    downstream outage) without amplifying a permanent poison message
    forever; after 3 it waits in the DLQ for a human.
28. **How do you keep the frontend working when the API is down?**
    Seed fallback + a visible "Sample data" badge, and no fake
    success: ordering refuses to pretend it worked offline.
29. **What is the difference between `order-retry` and redelivery?**
    Redelivery replays the same partition offset; the retry topic
    requeues with a counter and delay semantics while the main
    partition keeps flowing.
30. **Describe a failure you verified.**
    Stopping the broker mid-order leaves the outbox row pending; on
    restart the relay publishes it and the lifecycle completes. The
    evidence is in VERIFICATION.md, not a claim.

## Telugu lo ardam

**Interview ki ela prepare avali?** Prati question ki project lo oka file, oka command, oka output chupinchagaligithe — adhi nijamaina preparation. "Kafka ante enti" ani adigithe definition cheppakunda, "nenu ee project lo 18 topics, 7 consumer groups run chesa, DLQ lo poison message chusa" ani cheppu. Interviewer ki adhi nachutundi.
