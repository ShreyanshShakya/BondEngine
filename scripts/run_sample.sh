#!/usr/bin/env bash
set -euo pipefail
STARTED_AT="$(date +%s)"

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
IMAGE="bondforge-yubi-assignment:local"
CONTAINER="bondforge-yubi-assignment-demo"
PORT="${BONDFORGE_DEMO_PORT:-18080}"
BASE_URL="http://127.0.0.1:${PORT}"

cleanup() {
  docker rm --force "$CONTAINER" >/dev/null 2>&1 || true
}
trap cleanup EXIT

cd "$ROOT"
docker build --tag "$IMAGE" .
cleanup
docker run --detach \
  --name "$CONTAINER" \
  --publish "127.0.0.1:${PORT}:8000" \
  --read-only \
  --tmpfs /tmp:rw,noexec,nosuid,size=16m \
  --cap-drop ALL \
  --security-opt no-new-privileges:true \
  "$IMAGE" >/dev/null

ready=0
for _ in $(seq 1 30); do
  if curl --silent --fail "$BASE_URL/health" >/dev/null; then
    ready=1
    break
  fi
  sleep 2
done
if [[ "$ready" -ne 1 ]]; then
  docker logs "$CONTAINER"
  echo "BondForge API did not become healthy within 60 seconds." >&2
  exit 1
fi

echo "Submitting sample fixed-rate bond pricing request..."
curl --silent --show-error --fail \
  --header "Content-Type: application/json" \
  --data-binary @"$ROOT/examples/sample_pricing_request.json" \
  "$BASE_URL/v1/pricing" | python -c '
import json
import sys
from decimal import Decimal

result = json.load(sys.stdin)
required = ("bond_id", "clean_price", "dirty_price", "accrued_interest", "cash_flows")
missing = [key for key in required if key not in result]
if missing:
    raise SystemExit(f"Missing response fields: {missing}")
clean = Decimal(result["clean_price"])
dirty = Decimal(result["dirty_price"])
accrued = Decimal(result["accrued_interest"])
if dirty != clean + accrued:
    raise SystemExit("Dirty-price identity failed: dirty != clean + accrued interest")
if not result["cash_flows"]:
    raise SystemExit("Pricing response contains no cash flows")
print(json.dumps({
    "bond_id": result["bond_id"],
    "pricing_method": result["pricing_method"],
    "clean_price": result["clean_price"],
    "dirty_price": result["dirty_price"],
    "accrued_interest": result["accrued_interest"],
    "cash_flow_count": len(result["cash_flows"]),
    "invariant": "dirty_price = clean_price + accrued_interest"
}, indent=2))
'
ELAPSED_SECONDS="$(( $(date +%s) - STARTED_AT ))"
if [[ "$ELAPSED_SECONDS" -gt 180 ]]; then
  echo "Sample execution exceeded the 180-second assignment limit: ${ELAPSED_SECONDS}s" >&2
  exit 1
fi
echo "Sample end-to-end pricing completed successfully in ${ELAPSED_SECONDS}s (limit: 180s)."
