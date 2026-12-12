# Troubleshooting

## Broker / Kafka

| Symptom | Likely cause | Fix |
| --- | --- | --- |
| `kafka-topics.sh` → connection refused | Broker not running | Start it (SETUP.md Option A) and wait ~10 s; check `ss -ltnp \| grep 9094` |
| `OutOfMemoryError` in a Kafka CLI tool | Small JVM heap in this sandbox | `export KAFKA_HEAP_OPTS="-Xmx512M"` before running the CLI (the broker itself runs with `-Xms1G -Xmx1G` in this environment) |
| `NoBrokersAvailable` from kafka-python | Wrong `KAFKA_BOOTSTRAP_SERVERS` | Match it to the running broker (`localhost:9094` local, `kafka:9092` in Compose) |
| Topics missing after restart | Data dir wiped (`/tmp/kafka-foodflow` removed) | Re-run `infrastructure/create-topics.sh` (idempotent) |
| `LEADER_NOT_AVAILABLE` briefly | Broker still electing leaders | Wait and retry; check `kafka-topics.sh --describe` |

## Backend / API

| Symptom | Likely cause | Fix |
| --- | --- | --- |
| `401 missing bearer token` | No login / expired session | Log in again; sessions last 7 days |
| `403 role not allowed` | Wrong role for the portal | Use the matching demo account (SETUP.md) |
| `409 illegal transition` | State machine rejected the step | Read the current status first (`GET /api/orders/{id}`) and follow ORDER_LIFECYCLE.md |
| `400 unknown coupon` / minimum order | Coupon rules | `FRESH50` (50% up to Rs 100, no minimum), `WELCOME100` (Rs 100 off, min Rs 299) |
| Order stuck at PLACED | Consumers not running or Kafka down | Check `RUN_CONSUMERS=1`, broker reachable, outbox pending count at `/api/metrics` |
| Frontend shows "Sample data" | API unreachable | Start the backend; the badge means demo fallback is active, not live data |
| `address already in use :8000` | Another backend running | Stop it or set `PORT=8001` |

## Events / DLQ

| Symptom | Likely cause | Fix |
| --- | --- | --- |
| Events in `order-retry` | Handler threw (see backend log) | Fix the cause; the retry consumer replays them automatically |
| Events in `order-dead-letter` | Failed 3 times | Inspect via Kafka UI / console consumer; fix data; republish by hand if needed |
| Duplicate payment rows | None expected — payments are unique per order | If you see one, a second producer wrote directly; check for stray processes |
| Lag growing (`check-lag.sh`) | A consumer group is down or slow | Restart the backend (threads restart) or scale that group; check for poison messages |

## Tests

| Symptom | Likely cause | Fix |
| --- | --- | --- |
| `ModuleNotFoundError: foodflow` | Wrong working directory / venv | Run from the repo root with the project venv active |
| Integration test times out | Broker not on `:9094`, or the other build's broker still owns the slot | Wait for the slot (see VERIFICATION.md) and confirm topics list before running |

## Telugu lo ardam

**Troubleshooting ante enti?** Problem vachinappudu mundu error message chadivi, table lo reason chudandi. Chala sarlu broker run avvaledu, leka token expire ayyindi, leka order wrong step lo undi — anni small fixes. Error ni bayapadakandi, adi em cheptundo chadivi fix cheyandi.
