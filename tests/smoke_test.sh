#!/bin/bash
# Smoke test: checks that the main pages answer.
# Usage: bash tests/smoke_test.sh http://localhost:8080
# In the pipeline ORIGIN_SECRET is set, so we send the same header Cloudflare adds.
URL=${1:-http://localhost:8080}
FAILED=0
EXTRA=()
if [ -n "$ORIGIN_SECRET" ]; then
  # remove newlines/spaces in case they were pasted with the secret
  ORIGIN_SECRET=$(printf '%s' "$ORIGIN_SECRET" | tr -d '\r\n ')
  EXTRA=(-k -H "X-Origin-Secret: $ORIGIN_SECRET")
fi

check() {
  CODE=$(curl -s -o /dev/null -w "%{http_code}" "${EXTRA[@]}" "$@")
  echo "$CODE  $*"
  echo "$CODE" | grep -qE "^(200|201)$" || FAILED=1
}

check "$URL/"
check "$URL/api/health"
check "$URL/api/wallets"
check -X POST "$URL/api/transfer" -H "Content-Type: application/json" -d '{"from_id":1,"to_id":2,"amount":10}'

if [ $FAILED -eq 0 ]; then echo "SMOKE TEST PASSED"; else echo "SMOKE TEST FAILED"; exit 1; fi
