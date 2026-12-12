#!/usr/bin/env bash
# FoodFlow — end-to-end demo against a running backend + Kafka.
# 1. Start the backend:  KAFKA_BOOTSTRAP_SERVERS=localhost:9094 python run.py
# 2. In another shell:   ./scripts/demo.sh
set -euo pipefail
BASE="${BASE:-http://localhost:8000}"
echo "== health =="
curl -s "$BASE/api/health"; echo
echo "== login (demo customer) =="
TOKEN=$(curl -s -X POST "$BASE/api/auth/login" -H 'Content-Type: application/json' \
  -d '{"email":"customer@foodflow.demo","password":"demo1234"}' | python3 -c "import sys,json;print(json.load(sys.stdin)['token'])")
echo "token: ${TOKEN:0:12}..."
echo "== restaurants =="
curl -s "$BASE/api/restaurants" -H "Authorization: Bearer $TOKEN" | head -c 400; echo
echo "== create order (first restaurant, first menu item) =="
RID=$(curl -s "$BASE/api/restaurants" -H "Authorization: Bearer $TOKEN" | python3 -c "import sys,json;print(json.load(sys.stdin)[0]['id'])")
MID=$(curl -s "$BASE/api/restaurants/$RID/menu" -H "Authorization: Bearer $TOKEN" | python3 -c "import sys,json;print(json.load(sys.stdin)[0]['id'])")
curl -s -X POST "$BASE/api/orders" -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' \
  -d "{\"restaurant_id\":$RID,\"items\":[{\"menu_item_id\":$MID,\"qty\":1}],\"payment_method\":\"UPI\"}"; echo
echo "done — watch the backend log for order-created -> payment-completed -> restaurant-order-received"
