# Setup

## Option A — local run (no Docker)

Prerequisites: Python 3.10+, Java 17, Kafka 3.8.0 binaries.

```bash
# 1. Start a single-node KRaft broker on :9094 (separate data dir!)
CLUSTER_ID=$(/opt/kafka/bin/kafka-storage.sh random-uuid)
mkdir -p /tmp/kafka-foodflow/data
cp infrastructure/kraft/server.properties /tmp/kafka-foodflow/server.properties
/opt/kafka/bin/kafka-storage.sh format -t "$CLUSTER_ID" -c /tmp/kafka-foodflow/server.properties
KAFKA_HEAP_OPTS="-Xmx512M" /opt/kafka/bin/kafka-server-start.sh -daemon /tmp/kafka-foodflow/server.properties

# 2. Create the 18 topics
BOOTSTRAP_SERVERS=localhost:9094 ./infrastructure/create-topics.sh

# 3. Backend + frontend
python -m venv /tmp/foodflow-venv
/tmp/foodflow-venv/bin/pip install -r requirements.txt
KAFKA_BOOTSTRAP_SERVERS=localhost:9094 /tmp/foodflow-venv/bin/python run.py
# Open http://localhost:8000 — API docs at http://localhost:8000/docs
```

Stop the broker: `scripts/reset.sh` (kills the broker and removes
`/tmp/kafka-foodflow` only).

## Option B — Docker Compose

```bash
docker compose -f infrastructure/docker-compose.yml up -d
# Kafka :9092, Schema Registry :8081, Kafka UI :8080,
# backend :8000, Prometheus :9090, Grafana :3000 (admin / foodflow-demo)
docker compose -f infrastructure/docker-compose.yml -f infrastructure/docker-compose.3brokers.yml up -d
# ^ 3-broker cluster instead of one
```

Docker was NOT available in the build environment, so the Compose files
were YAML-validated only — see VERIFICATION.md. Run them on a machine
with Docker to verify containers end to end.

## Demo accounts

Password `demo1234` for every demo account (demo-only, never real secrets):

| Email | Role | Portal |
| --- | --- | --- |
| `customer@foodflow.demo` | customer | Customer app |
| `owner@foodflow.demo` | owner | Restaurant portal |
| `partner@foodflow.demo` | partner | Delivery portal |
| `admin@foodflow.demo` | admin | Admin dashboard |

## Environment variables

See `.env.example`. The important ones:

| Variable | Default | Meaning |
| --- | --- | --- |
| `KAFKA_BOOTSTRAP_SERVERS` | `localhost:9094` | Broker address |
| `KAFKA_ENABLED` | `1` | `0` disables the outbox relay (handlers still callable directly) |
| `RUN_CONSUMERS` | `0` (`1` in `run.py`) | Start consumer threads in-process |
| `SCHEMA_REGISTRY_URL` | `http://localhost:8081` | Schema Registry |
| `FOODFLOW_DATA_DIR` | `data/` | SQLite files live here |
| `PORT` | `8000` | HTTP port |

## Tests

```bash
python -m pytest tests/unit -v            # 25 tests, no broker needed
KAFKA_BOOTSTRAP_SERVERS=localhost:9094 python -m pytest tests/integration -v -m kafka
# ^ needs the live broker from Option A running
```

## Telugu lo ardam

**Setup ante enti?** Mundu Kafka broker start cheyali (post office open cheyali), tarvata topics create cheyali (dabbalu ready cheyali), tarvata backend run cheyali (app open cheyali). Demo accounts tho login chesi order chesi chudandi — prati step Kafka dwara jarugutundi.
