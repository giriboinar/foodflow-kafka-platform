#!/usr/bin/env bash
# FoodFlow — create all 18 topics (idempotent).
# Usage: BOOTSTRAP_SERVERS=localhost:9094 ./infrastructure/create-topics.sh
set -euo pipefail
BOOTSTRAP_SERVERS="${BOOTSTRAP_SERVERS:-localhost:9092}"
PARTITIONS="${PARTITIONS:-3}"
REPLICATION_FACTOR="${REPLICATION_FACTOR:-1}"
KAFKA_BIN="${KAFKA_BIN:-/opt/kafka/bin}"

TOPICS=(
  customer-registered order-created payment-initiated payment-completed
  payment-failed restaurant-order-received restaurant-order-accepted
  restaurant-order-rejected food-preparing food-ready delivery-assigned
  delivery-location-updated order-picked-up order-delivered order-cancelled
  notification-events order-retry order-dead-letter order-stats
)

for topic in "${TOPICS[@]}"; do
  "$KAFKA_BIN/kafka-topics.sh" --bootstrap-server "$BOOTSTRAP_SERVERS" \
    --create --if-not-exists --topic "$topic" \
    --partitions "$PARTITIONS" --replication-factor "$REPLICATION_FACTOR"
done
echo "topics ready on $BOOTSTRAP_SERVERS"
