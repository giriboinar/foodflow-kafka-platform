# FoodFlow — Good Food. Fast Delivery.

### ▶️ Live demo (runs in your browser, no install needed)

**https://giriboinar.github.io/foodflow-kafka-platform/**

The demo opens the real customer app with sample restaurants and dishes. It shows a **"Sample data"** badge because GitHub Pages has no backend — ordering, login, and live tracking work fully when you run the backend locally (see Quick start below).

> To switch the demo on: repo **Settings → Pages → Build and deployment → Deploy from a branch → Branch: `main`, folder: `/docs` → Save**. The link above goes live a minute later.

| Chicken Biryani | Mutton Biryani | Margherita Pizza |
|---|---|---|
| <img src="https://images.unsplash.com/photo-1563379091339-03b21ab4a4f8?auto=format&fit=crop&w=800&q=80" alt="Chicken Biryani" width="320"> | <img src="https://images.unsplash.com/photo-1589302168068-964664d93dc0?auto=format&fit=crop&w=800&q=80" alt="Mutton Biryani" width="320"> | <img src="https://images.unsplash.com/photo-1565299624946-b28f40a0ae38?auto=format&fit=crop&w=800&q=80" alt="Margherita Pizza" width="320"> |
| Crispy Chicken Burger | French Fries | Gulab Jamun |
| <img src="https://images.unsplash.com/photo-1568901346375-23c9450c58cd?auto=format&fit=crop&w=800&q=80" alt="Crispy Chicken Burger" width="320"> | <img src="https://images.unsplash.com/photo-1573080496219-bb080dd4f877?auto=format&fit=crop&w=800&q=80" alt="French Fries" width="320"> | <img src="https://images.unsplash.com/photo-1488477181946-6428a0291777?auto=format&fit=crop&w=800&q=80" alt="Gulab Jamun" width="320"> |

## What this project is

FoodFlow is a complete, production-style food delivery platform, similar in scope to Swiggy and Zomato. A customer browses restaurants, builds a cart, checks out, and tracks an order through eight lifecycle stages. A restaurant owner manages incoming orders and the menu. A delivery partner accepts deliveries and confirms pickup and drop-off. An admin watches the whole platform: users, restaurants, orders, revenue, and Kafka health.

Every step of an order is an **Apache Kafka event**. The services never call each other directly for order state — they publish and consume events. That is the whole point of this project: a realistic, event-driven system built around Kafka, with real code you can run, break, and inspect.

## The four applications

| Application | File | What it does |
|---|---|---|
| Customer app | `frontend/index.html` | Home, search, categories, restaurant list, menus, cart, coupons, checkout, live tracking, order history, reorder, cancellation rules. |
| Restaurant portal | `frontend/restaurant.html` | Dashboard, incoming orders, accept/reject, preparation status, food-ready, menu management, availability toggles, statistics. |
| Delivery portal | `frontend/delivery.html` | Availability toggle, assigned deliveries, accept, pickup and delivery confirmation, simulated GPS route, history, earnings. |
| Admin dashboard | `frontend/admin.html` | Totals (customers, restaurants, partners, orders, revenue), order-status analytics, management tables, event statistics, consumer-lag monitoring. |

All four are responsive (desktop, tablet, mobile), use one shared stylesheet, and work without a build step. If the backend is offline, they fall back to embedded sample data and say so with a badge — they never fake a successful order.

## Architecture

```
┌─────────────┐   HTTP/REST   ┌──────────────────────┐
│  4 portals  ├──────────────►│  FastAPI backend     │
│  (static)   │               │  7 services          │
└─────────────┘               └──────┬───────────────┘
                                     │ outbox table
                                     ▼
                              ┌──────────────┐
                              │ Kafka (KRaft)│  18 topics, 3 partitions
                              │ 1 or 3 broker│
                              └──────┬───────┘
              ┌──────────────────────┼──────────────────────┐
              ▼                      ▼                      ▼
     Consumer groups          Retry → DLQ            Stream aggregator
   (orders, payments,      (3 attempts, then     (per-restaurant counts
    restaurant, delivery,    order-dead-letter)     + revenue)
    notifications, tracking)
```

### The seven services

Each service owns its own SQLite database and publishes its state changes through a transactional **outbox** table, so a database write and its Kafka event can never disagree: either both happen or neither does. A relay thread reads the outbox and publishes with an idempotent producer (`acks=all`, `enable.idempotence=true`).

| Service | Owns | Publishes | Consumes |
|---|---|---|---|
| Customers | Registration, profiles, addresses | `customer-registered` | — |
| Orders | Order state machine, cart totals, coupons | `order-created`, `order-cancelled` | `payment-completed`, `payment-failed`, `restaurant-order-accepted/rejected`, `food-ready`, `delivery-assigned`, `order-picked-up`, `order-delivered` |
| Payments | Mock payment provider, idempotency keys | `payment-initiated`, `payment-completed`, `payment-failed` | `order-created` |
| Restaurants | Menus, availability, accept/reject | `restaurant-order-received/accepted/rejected`, `food-preparing`, `food-ready` | `order-created`, `payment-completed` |
| Delivery | Assignment, simulated GPS route | `delivery-assigned`, `delivery-location-updated`, `order-picked-up`, `order-delivered` | `food-ready` |
| Notifications | In-app notifications | `notification-events` (consumed) | `notification-events` |
| Tracking | Delivery trail, ETAs | — | `delivery-location-updated`, `order-picked-up`, `order-delivered` |

### The 18 Kafka topics

`customer-registered`, `order-created`, `payment-initiated`, `payment-completed`, `payment-failed`, `restaurant-order-received`, `restaurant-order-accepted`, `restaurant-order-rejected`, `food-preparing`, `food-ready`, `delivery-assigned`, `delivery-location-updated`, `order-picked-up`, `order-delivered`, `order-cancelled`, `notification-events`, `order-retry`, `order-dead-letter`.

Delivery semantics are documented honestly in [KAFKA_GUIDE.md](docs/KAFKA_GUIDE.md): Kafka alone does **not** give exactly-once processing across databases. This project gets reliability from the outbox pattern (at-least-once publishing) plus idempotent consumers (deduplication on `event_id`).

## The order lifecycle

```
PLACED --order-created--> payment --> PAYMENT_CONFIRMED --restaurant-order-received-->
ACCEPTED --> PREPARING --> READY --> ASSIGNED --> PICKED_UP --> DELIVERED
```

Rejected and cancelled orders branch off the main path with their own events. Illegal transitions (for example, delivering an order that was never accepted) are rejected with HTTP 409 and logged. Failures go to `order-retry` (3 attempts, `retry-count` header) and then to `order-dead-letter`. Full rules: [ORDER_LIFECYCLE.md](docs/ORDER_LIFECYCLE.md).

## Quick start

```bash
# 1. Kafka (KRaft, single broker on :9094) — full commands in docs/SETUP.md
# 2. Backend + frontend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
KAFKA_BOOTSTRAP_SERVERS=localhost:9094 python run.py
# Open http://localhost:8000
```

With Docker instead: `docker compose -f infrastructure/docker-compose.yml up -d` (Kafka, Schema Registry, kafbat-ui, backend).

Demo logins (password `demo1234` for all — demo-only, documented in SETUP.md):

| Role | Email |
| --- | --- |
| Customer | `customer@foodflow.demo` |
| Restaurant owner | `owner@foodflow.demo` |
| Delivery partner | `partner@foodflow.demo` |
| Admin | `admin@foodflow.demo` |

> **Payments are a clearly-labelled mock.** No real money moves. GPS tracking is simulated and labelled as such.

## What is inside

| Area | Contents |
| --- | --- |
| `frontend/` | The four portals (static HTML/CSS/JS, no build step) + shared store and API clients. |
| `docs/` | The same portals as a static GitHub Pages demo snapshot + all guides below. |
| `backend/foodflow/` | FastAPI app, 7 services, outbox relay, consumer groups, security (PBKDF2 hashing, expiring tokens). |
| `infrastructure/` | Docker Compose (1-broker default + 3-broker override, KRaft), topic creation script, KRaft properties. |
| `schemas/` | JSON Schemas v1 + backward-compatible v2 + Schema Registry client. |
| `streams/` | Python aggregation job + Java Kafka Streams topology. |
| `monitoring/` | Prometheus config, Grafana dashboard, consumer-lag script. |
| `tests/` | 25 unit tests + a live-broker integration test. |
| `docs/*.md` | Architecture, API guide, Kafka guide, setup, lifecycle, troubleshooting, interview questions. |

## Verification

See [VERIFICATION.md](VERIFICATION.md) for the dated evidence log. Verified for real: **25/25 unit tests pass** (state machine, coupons, security, outbox relay, retry→DLQ, full API lifecycle); a real HTTP smoke test returned 200 on all four pages and the API docs; all 49 food/restaurant image URLs returned HTTP 200.

Honestly **not** verified in the build environment (all marked in VERIFICATION.md): the live-broker integration test did not run — the machine ran out of memory starting a broker (4 attempts); Docker containers never ran (no Docker here); live Schema Registry, Java Streams compilation, and Grafana visuals were not tested. The integration test is complete and runnable on a machine with RAM: `KAFKA_BOOTSTRAP_SERVERS=localhost:9094 pytest tests/integration -v -m kafka`.

## Documentation

- [ARCHITECTURE.md](docs/ARCHITECTURE.md) — system design, data flow, diagrams.
- [API_GUIDE.md](docs/API_GUIDE.md) — every endpoint, with examples.
- [KAFKA_GUIDE.md](docs/KAFKA_GUIDE.md) — topics, producers, consumers, delivery semantics.
- [SETUP.md](docs/SETUP.md) — local and Docker setup, step by step.
- [ORDER_LIFECYCLE.md](docs/ORDER_LIFECYCLE.md) — states, transitions, failure paths.
- [TROUBLESHOOTING.md](docs/TROUBLESHOOTING.md) — common errors and fixes.
- [INTERVIEW_QUESTIONS.md](docs/INTERVIEW_QUESTIONS.md) — 30 Kafka + event-driven interview questions with answers.

## License

MIT — free to use, learn from, and modify.
