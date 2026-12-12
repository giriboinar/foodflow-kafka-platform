# Verification log — FoodFlow

Dated evidence. Every claim below comes from a command actually run in
the build environment. Items marked NOT VERIFIED were not run here and
must not be presented as verified.

## Environment (verified 12 Dec 2026)

- Python 3.12.3, Java OpenJDK 17.0.21.1, Apache Kafka 3.8.0 binaries at
  `/opt/kafka` (reused from the shared build machine image).
- No Docker in this environment (`docker: command not found`).
- Maven installed via apt (maven-install exit 0) but Maven Central was
  unreachable (SSL transfer failure) — see Java Streams below.
- Dependencies installed in `/tmp/foodflow-venv`:
  `fastapi 0.115.6, uvicorn, kafka-python 2.0.2, requests, jsonschema,
  httpx, pytest` — import check `DEPS_OK` passed.

## Unit tests (verified — run for real)

```
$ python -m pytest tests/unit -v
25 passed in ~5s
```

Covers: state-machine legal/illegal/terminal transitions, full
lifecycle transition chain, coupon math (FRESH50 cap, WELCOME100
minimum, free-delivery threshold, GST half-up rounding), password
hash/verify, event envelope build/validate/reject, outbox relay with a
fake producer (publish + mark published; Kafka-down keeps rows),
retry→DLQ routing (retry-count 0→`order-retry`, 3→`order-dead-letter`),
JSON-Schema validation of `order-created` v1 (good event passes, bad
event rejected), and the full API flow (register/login, discovery,
order + coupon math, payment + restaurant handlers, accept/preparing/
ready, delivery assignment/pickup/deliver, tracking route, history,
earnings, cancel rules, reject path, unavailable-item + bad-coupon
rejection, auth guards, idempotent order creation).

Two failures found and fixed during the run (both recorded honestly):
1. `seed.py` hardcoded `available=1`, ignoring seed data — fixed to use
   the seed's `available` flag; the unavailable-item test then passed.
2. `requests` was missing from the installed venv (present in
   `requirements.txt`) — installed; schema-client test then passed.

## HTTP smoke test (verified — real server, no Kafka)

Backend started with `KAFKA_ENABLED=0 RUN_CONSUMERS=0` on port 8001,
data dir `/tmp/foodflow-smoke` (throwaway):

```
GET  /api/health        -> {"status":"ok","service":"foodflow","kafka_enabled":false}
GET  /                  -> 200   (customer app)
GET  /restaurant.html   -> 200
GET  /delivery.html     -> 200
GET  /admin.html        -> 200
GET  /css/app.css       -> 200
GET  /docs              -> 200   (OpenAPI)
POST /api/auth/login    -> 200, token issued (demo customer)
GET  /api/restaurants   -> 8 restaurants, first: South Spice
GET  /api/metrics       -> orders 0, published 0, pending 4 (seed
                            customer-registered outbox rows, expected
                            with Kafka disabled), dlq 0
```

Server stopped afterwards; no stray uvicorn process remained
(`ps` check: 0).

## Frontend (built by a separate worker, checked here)

- 13 files, 2,520 lines, static only, no build step.
- `node --check` passed on all 7 JS files; all 4 HTML files parse.
- Images: 76 candidate Unsplash URLs probed with `curl -sI`; 74
  returned HTTP 200, 2 returned 404 and were excluded. Final manifest
  re-verified 49/49 entries at HTTP 200. Only `images.unsplash.com`
  is hotlinked.
- Seed: 8 restaurants / 40 menu items; backend `data/seed.json` was
  regenerated from `frontend/js/seed.js` so both carry identical
  names, prices, availability, and image URLs.
- Banned-word grep over all project sources (py/md/html/js/json/yml/
  xml/java) for prohibited branding terms: no hits.
- API integration NOT verified in a browser (no live-browser step in
  this environment); endpoint calls are coded to the contract in
  `docs/API_GUIDE.md` and exercised by the API unit tests above.

## Config validation (verified)

- `docker-compose.yml` (6 services), `docker-compose.3brokers.yml`
  (3 brokers), `prometheus.yml` — all parse as YAML.
- Grafana dashboard, images manifest, all 4 JSON Schemas, `seed.json`
  — all parse as JSON.
- Shell scripts are executable (`create-topics.sh`, `check-lag.sh`,
  `demo.sh`, `reset.sh`).

## Java Kafka Streams (NOT VERIFIED — compile failed)

`mvn -q -B compile` in `streams/java` failed: Maven could not download
`maven-resources-plugin:2.6` from Maven Central
("transfer failed ... Unsupported or unrecognized SSL message").
The topology source (`OrderStatsTopology.java`) is present and
reviewed, but it has never been compiled or run. Do not present it as
verified. The Python aggregator (`streams/aggregator.py`) covers the
same aggregation and its fold logic is unit-testable without a broker.

## Live-broker integration test — NOT RUN (honest record)

The broker slot DID free: `kafka-eventsphere/VERIFICATION.md` appeared
and no `kafka.Kafka` process remained. This build then attempted its
own single-node KRaft broker on port 9094 four times, all against
`/opt/kafka` 3.8.0 binaries with a fresh cluster id
(`KF1gTpoAQBOqSjHro-FRwg`) and a separate data dir
(`/tmp/kafka-foodflow`, since removed):

| Attempt | Heap | Result |
| --- | --- | --- |
| 1 | `-Xms512M -Xmx512M` | `OutOfMemoryError: Java heap space` in the controller thread; broker shut down; port 9094 never opened |
| 2 | `-Xms128M -Xmx256M`, metaspace 64M | Same OOM; shut down |
| 3 | `-Xms256M -Xmx320M`, 1 network / 2 IO threads, small socket buffers | Same OOM; shut down |
| 4 | `-Xms512M -Xmx512M`, tuned threads | Same OOM (2 occurrences in log); shut down |

Host memory during the attempts (`free -m`): 8 GB total, only
118–631 MB available — the shared VM was memory-starved (the sibling
build's own `kafka-topics.sh` had hit the same OOM earlier). No Kafka
broker could stay up, so `tests/integration/test_kafka_flow.py`
(marker `kafka`) was **never executed** and no broker claim is made
for it. The test file itself is complete and runnable on any machine
with a broker on `:9094`:

```
KAFKA_BOOTSTRAP_SERVERS=localhost:9094 python -m pytest tests/integration -v -m kafka
```

What the integration test would prove (when run): order-created →
payment-completed → restaurant-order-received → accepted → preparing
→ ready → assigned → picked-up → delivered, in order, on the broker,
with a fresh consumer group. Until it runs, the lifecycle is proven
only by the 25 unit/API tests above, which drive the same consumer
handlers directly.
