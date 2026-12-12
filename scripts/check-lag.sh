#!/usr/bin/env bash
# FoodFlow — consumer lag for every consumer group.
# Usage: BOOTSTRAP_SERVERS=localhost:9094 KAFKA_BIN=/opt/kafka/bin ./scripts/check-lag.sh
set -euo pipefail
BOOTSTRAP_SERVERS="${BOOTSTRAP_SERVERS:-localhost:9092}"
KAFKA_BIN="${KAFKA_BIN:-/opt/kafka/bin}"
for group in foodflow-payments foodflow-orders foodflow-restaurant foodflow-delivery foodflow-notifications foodflow-tracking foodflow-retry foodflow-dlq foodflow-aggregator; do
  echo "== $group =="
  "$KAFKA_BIN/kafka-consumer-groups.sh" --bootstrap-server "$BOOTSTRAP_SERVERS" \
    --group "$group" --describe 2>&1 | head -25 || echo "(group not found yet)"
done
