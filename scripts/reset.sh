#!/usr/bin/env bash
# FoodFlow — stop the local demo broker + remove demo runtime data.
# Usage: ./scripts/reset.sh   (broker data dir /tmp/kafka-foodflow only)
set -euo pipefail
if [ -f /tmp/kafka-foodflow/kafka.pid ]; then
  kill "$(cat /tmp/kafka-foodflow/kafka.pid)" 2>/dev/null || true
  echo "broker stopped"
fi
rm -rf /tmp/kafka-foodflow
echo "demo broker data removed (project data/seed.json untouched)"
