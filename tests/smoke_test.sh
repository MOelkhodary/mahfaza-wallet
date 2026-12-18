#!/bin/bash
# Smoke test: quick checks that the main pages answer correctly.
# Usage: ./tests/smoke_test.sh http://localhost:8080
URL=${1:-http://localhost:8080}
FAILED=0

check() {
  CODE=$(curl -s -o /dev/null -w "%{http_code}" "$@")
  echo "$CODE  $*"
  echo "$CODE" | grep -qE "^(200|201)$" || FAILED=1
}

check "$URL/"
check "$URL/api/health"
check "$URL/api/wallets"
check -X POST "$URL/api/transfer" -H "Content-Type: application/json" -d '{"from_id":1,"to_id":2,"amount":10}'

if [ $FAILED -eq 0 ]; then echo "SMOKE TEST PASSED"; else echo "SMOKE TEST FAILED"; exit 1; fi
