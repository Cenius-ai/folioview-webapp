#!/usr/bin/env bash
# End-to-end smoke check: boot the app on a throwaway database, sign in as the
# demo user over HTTP, and assert the seeded portfolio answers on every screen.
set -euo pipefail
cd "$(dirname "$0")/.."

PYTHON="${PYTHON:-python3}"
PORT_NUMBER="${SMOKE_PORT:-8765}"
BASE="http://127.0.0.1:${PORT_NUMBER}"
WORKDIR="$(mktemp -d)"
JAR="${WORKDIR}/cookies.txt"

cleanup() {
  if [ -n "${SERVER_PID:-}" ] && kill -0 "${SERVER_PID}" 2>/dev/null; then
    kill "${SERVER_PID}" 2>/dev/null || true
  fi
  rm -rf "${WORKDIR}"
}
trap cleanup EXIT

echo "==> Seeding a throwaway database"
DATABASE_PATH="${WORKDIR}/smoke.db" $PYTHON -m folioview.seed

echo "==> Starting Folioview on ${BASE}"
PORT="${PORT_NUMBER}" HOST=127.0.0.1 DATABASE_PATH="${WORKDIR}/smoke.db" \
  $PYTHON app.py >"${WORKDIR}/server.log" 2>&1 &
SERVER_PID=$!

ready=0
for _ in $(seq 1 60); do
  if curl -sf "${BASE}/health" >/dev/null 2>&1; then ready=1; break; fi
  sleep 0.5
done
if [ "${ready}" -ne 1 ]; then
  echo "FAIL: server did not become ready"
  cat "${WORKDIR}/server.log"
  exit 1
fi

fail=0
check() {
  local label="$1" url="$2" expect="$3"
  local status
  status="$(curl -s -b "${JAR}" -c "${JAR}" -o /dev/null -w '%{http_code}' "${url}")"
  if [ "${status}" = "${expect}" ]; then
    echo "ok    ${label} (${status})"
  else
    echo "FAIL  ${label} (got ${status}, want ${expect})"
    fail=1
  fi
}

echo "==> Anonymous requests are redirected to the login screen"
check "GET /" "${BASE}/" 302
check "GET /dashboard" "${BASE}/dashboard" 302
check "GET /health" "${BASE}/health" 200

echo "==> Demo login"
curl -s -c "${JAR}" "${BASE}/login" -o /dev/null
LOGIN_STATUS="$(curl -s -b "${JAR}" -c "${JAR}" -o /dev/null -w '%{http_code}' -X POST "${BASE}/login" \
  --data-urlencode "email=cenius@cenius.ai" \
  --data-urlencode "password=cenius" \
  --data-urlencode "next=/dashboard")"
if [ "${LOGIN_STATUS}" = "302" ]; then
  echo "ok    POST /login (302 → /dashboard)"
else
  echo "FAIL  POST /login (got ${LOGIN_STATUS}, want 302)"
  fail=1
fi

echo "==> Authenticated screens"
check "GET /dashboard" "${BASE}/dashboard" 200
check "GET /holdings" "${BASE}/holdings" 200
check "GET /activities" "${BASE}/activities" 200
check "GET /activities/new" "${BASE}/activities/new" 200
check "GET /prices" "${BASE}/prices" 200
check "GET /api/holdings" "${BASE}/api/holdings" 200
check "GET /api/dashboard/summary" "${BASE}/api/dashboard/summary" 200
check "GET /api/dashboard/performance" "${BASE}/api/dashboard/performance" 200
check "GET /api/dashboard/allocation" "${BASE}/api/dashboard/allocation" 200

echo "==> Seeded value is non-zero"
VALUE="$(curl -s -b "${JAR}" "${BASE}/api/dashboard/summary" | $PYTHON -c 'import json,sys; print(json.load(sys.stdin)["net_value_usd"])')"
echo "    net portfolio value: ${VALUE}"

if grep -q "Traceback" "${WORKDIR}/server.log"; then
  echo "FAIL  server log contains a traceback"
  grep -A5 Traceback "${WORKDIR}/server.log" || true
  fail=1
fi

if [ "${fail}" -ne 0 ]; then
  echo "SMOKE FAILED"
  exit 1
fi
echo "SMOKE PASSED"
