# FoodFlow — Good Food. Fast Delivery.

A complete, production-style food delivery platform powered by **Apache Kafka** as the central event streaming backbone. Four portals (customer, restaurant, delivery partner, admin), seven event-driven services, 18 Kafka topics, an outbox pattern for reliable publishing, retry + dead-letter handling, Schema Registry schemas, and Prometheus/Grafana monitoring.

> **Payments are a clearly-labelled mock.** No real money moves. GPS tracking is simulated. Nothing here claims exactly-once processing across databases — see [KAFKA_GUIDE.md](docs/KAFKA_GUIDE.md).

## Quick start (local, no Docker needed)

```bash
# 1. Kafka (KRaft, single broker on :9094) — see docs/SETUP.md for commands
# 2. Backend + frontend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
KAFKA_BOOTSTRAP_SERVERS=localhost:9094 python run.py
# Open http://localhost:8000
```

Demo logins (password `demo1234` for all — demo-only, documented in SETUP.md):

| Role | Email |
| --- | --- |
| Customer | `customer@foodflow.demo` |
| Restaurant owner | `owner@foodflow.demo` |
| Delivery partner | `partner@foodflow.demo` |
| Admin | `admin@foodflow.demo` |

With Docker instead: `docker compose -f infrastructure/docker-compose.yml up -d`
(see [SETUP.md](docs/SETUP.md)).

## What is inside

| Area | Contents |
| --- | --- |
| `frontend/` | Customer app, restaurant portal, delivery portal, admin dashboard (static, no build step). Falls back to sample data with a badge when the API is offline. |
| `backend/foodflow/` | FastAPI app + 7 services (customers, orders, payments, restaurants, delivery, notifications, tracking), outbox relay, consumer groups. |
| `infrastructure/` | Docker Compose (1 + 3 broker KRaft), topic creation script, KRaft properties. |
| `schemas/` | JSON Schemas (v1 + v2 evolution) + Schema Registry client. |
| `streams/` | Python aggregation job + Java Kafka Streams topology. |
| `monitoring/` | Prometheus config, Grafana dashboard, consumer-lag script. |
| `tests/` | 25 unit tests + a live-broker integration test. |
| `docs/` | Architecture, API guide, Kafka guide, setup, lifecycle, troubleshooting, interview questions. |

## The order lifecycle (events)

```
PLACED --order-created--> payment --> PAYMENT_CONFIRMED --restaurant-order-received-->
ACCEPTED --> PREPARING --> READY --> ASSIGNED --> PICKED_UP --> DELIVERED
```

Every transition is a Kafka event on its own topic; failures go to `order-retry` (3 attempts) then `order-dead-letter`. Full details: [ORDER_LIFECYCLE.md](docs/ORDER_LIFECYCLE.md).

## Verification

See [VERIFICATION.md](VERIFICATION.md) for the dated evidence log: every command run, real outputs, test results, and an honest list of what was NOT verified in this environment (Docker containers, live Schema Registry, Java Streams compile, Grafana visuals).

## Telugu lo ardam (simple Telugu explanation)

**FoodFlow ante enti?** Swiggy/Zomato laaga food order chese app. Customer order chestadu, restaurant accept chestundi, delivery partner teesuku veltadu — ee anni steps Kafka ane message system dwara matladukuntayi.

**Kafka ante enti?** Oka post office laantidi. Prati service (order, payment, restaurant, delivery) thana pani ayyaka oka message (event) post chestundi; inkoka service aa message chadivi thana pani chestundi. Services direct ga matladukovu — Kafka madhyalo untundi, kabatti oka service down ayina messages povu.

**Ee project lo nuvvu nerchukunedhi:** topics, producers, consumers, consumer groups, offsets, retries, dead-letter queue, outbox pattern, schema evolution, monitoring — anni nijamaina code tho, nijamaina Kafka broker tho verify chesindi.
