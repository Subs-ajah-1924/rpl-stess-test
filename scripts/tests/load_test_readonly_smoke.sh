#!/usr/bin/env bash
set -euo pipefail

ROOT=$(cd "$(dirname "$0")/../.." && pwd)
K6=${K6:-/usr/bin/k6}
if ! command -v "$K6" >/dev/null 2>&1; then
  echo "k6 not found: $K6" >&2
  exit 2
fi

TMP=$(mktemp -d)
PORT=$((19000 + $$ % 1000))
SERVER_PID=
cleanup() {
  if [[ -n "$SERVER_PID" ]]; then kill "$SERVER_PID" 2>/dev/null || true; wait "$SERVER_PID" 2>/dev/null || true; fi
  rm -rf "$TMP"
}
trap cleanup EXIT

FAIL_FILE="$TMP/fail-mode" node - "$PORT" <<'NODE' >"$TMP/server.log" 2>&1 &
const http = require('node:http');
const port = Number(process.argv[2]);
const counts = new Map();
const server = http.createServer((req, res) => {
  if (req.method !== 'GET') {
    res.writeHead(405).end();
    return;
  }
  counts.set(req.url, (counts.get(req.url) || 0) + 1);
  if (req.url === '/health' && require('node:fs').existsSync(process.env.FAIL_FILE)) {
    res.writeHead(503, { 'content-type': 'application/json' }).end('{"error":"stub failure"}');
    return;
  }
  const body = req.url === '/health'
    ? '{"status":"ok","database":"ok"}'
    : req.url === '/api/mata-kuliah' ? '[]' : '<html>stub</html>';
  res.writeHead(200, { 'content-type': req.url.startsWith('/api/') || req.url === '/health' ? 'application/json' : 'text/html' });
  res.end(body);
});
server.listen(port, '127.0.0.1');
process.on('SIGTERM', () => server.close(() => process.exit(0)));
NODE
SERVER_PID=$!

for _ in $(seq 1 50); do
  if node -e "fetch('http://127.0.0.1:$PORT/health').then(r=>process.exit(r.status===200?0:1)).catch(()=>process.exit(1))"; then break; fi
  sleep 0.1
done

run_k6() {
  env BASE_URL="http://127.0.0.1:$PORT" "$@" "$K6" run "$ROOT/scripts/load_test_readonly.js"
}

run_k6 TEST_MODE=rate TARGET_RPS=12 DURATION=2s VUS=6 OUTPUT_JSON="$TMP/rate.json" >"$TMP/rate.log" 2>&1
node - "$TMP/rate.json" "http://127.0.0.1:$PORT" <<'NODE'
const fs = require('node:fs');
const report = JSON.parse(fs.readFileSync(process.argv[2], 'utf8'));
if (report.metadata.base_url !== process.argv[3] || report.metadata.test_mode !== 'rate') throw new Error('missing rate metadata');
if (report.metadata.target_rps !== 12) throw new Error('wrong target RPS');
if (report.summary.http_request_count < 18) throw new Error(`too few requests: ${report.summary.http_request_count}`);
for (const endpoint of ['homepage', 'catalog', 'health']) {
  if (!report.metrics.per_endpoint?.[endpoint]) throw new Error(`missing metrics for ${endpoint}`);
  const count = report.metrics.per_endpoint[endpoint].request_count;
  if (count < 6 || count > 10) throw new Error(`${endpoint} rate was not evenly distributed: ${count}`);
}
NODE

run_k6 TEST_MODE=vus VUS=3 DURATION=1s MAX_VUS=3 OUTPUT_JSON="$TMP/vus.json" >"$TMP/vus.log" 2>&1
node - "$TMP/vus.json" <<'NODE'
const fs = require('node:fs');
const report = JSON.parse(fs.readFileSync(process.argv[2], 'utf8'));
if (report.metadata.test_mode !== 'vus' || report.metadata.vus !== 3) throw new Error('wrong VU metadata');
if (report.summary.http_request_count < 3) throw new Error('VU run sent no requests');
NODE

touch "$TMP/fail-mode"
if run_k6 TEST_MODE=rate TARGET_RPS=3 DURATION=1s VUS=3 OUTPUT_JSON="$TMP/fail.json" >"$TMP/fail.log" 2>&1; then
  echo 'failing stub unexpectedly passed thresholds' >&2
  exit 1
fi
node - "$TMP/fail.json" <<'NODE'
const fs = require('node:fs');
const report = JSON.parse(fs.readFileSync(process.argv[2], 'utf8'));
if (!(report.summary.error_rate > 0)) throw new Error('HTTP failure rate missing');
if (!(report.summary.check_failure_rate > 0)) throw new Error('check failure rate missing');
NODE

echo 'load_test_readonly smoke passed'
