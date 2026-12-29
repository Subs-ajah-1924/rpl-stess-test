#!/usr/bin/env bash
set -euo pipefail

ROOT=$(cd "$(dirname "$0")/../.." && pwd)
K6=${K6:-/usr/bin/k6}
if ! command -v "$K6" >/dev/null 2>&1; then
  echo "k6 not found: $K6" >&2
  exit 2
fi

TMP=$(mktemp -d)
PORT=$((20000 + $$ % 1000))
SERVER_PID=
BARRIER_PID=
TOKEN=local-stub-token
RUN_ID=raceunit
cleanup() {
  if [[ -n "$SERVER_PID" ]]; then kill "$SERVER_PID" 2>/dev/null || true; wait "$SERVER_PID" 2>/dev/null || true; fi
  if [[ -n "$BARRIER_PID" ]]; then kill "$BARRIER_PID" 2>/dev/null || true; wait "$BARRIER_PID" 2>/dev/null || true; fi
  rm -rf "$TMP"
}
trap cleanup EXIT

cat >"$TMP/users.json" <<'JSON'
[
  {"nim":"straceunit0001","password":"secretpass-one"},
  {"nim":"straceunit0002","password":"secretpass-two"},
  {"nim":"straceunit0003","password":"secretpass-three"}
]
JSON

FAIL_FILE="$TMP/fail-mode" node - "$PORT" <<'NODE' >"$TMP/server.log" 2>&1 &
const http = require('node:http');
const fs = require('node:fs');
const port = Number(process.argv[2]);
let raceRequests = 0;
let winnerNim = null;
const server = http.createServer((req, res) => {
  let body = '';
  req.on('data', (chunk) => { body += chunk; });
  req.on('end', () => {
    const payload = body ? JSON.parse(body) : {};
    if (req.method === 'POST' && req.url === '/api/auth/login') {
      res.writeHead(200, { 'content-type': 'application/json' });
      res.end(JSON.stringify({ access_token: `SECRET_TOKEN_${payload.id_user}`, token_type: 'bearer', user: { id: payload.id_user, role: 'mahasiswa', nama: 'Test' } }));
      return;
    }
    if (req.method === 'POST' && req.url === '/api/krs/isi') {
      raceRequests += 1;
      const status = fs.existsSync(process.env.FAIL_FILE) || raceRequests === 1 ? 201 : 409;
      if (status === 201 && winnerNim === null) winnerNim = payload.nim;
      res.writeHead(status, { 'content-type': 'application/json' });
      res.end(JSON.stringify({ nim: payload.nim, id_kelas: payload.id_kelas, detail: status === 409 ? 'Kuota kelas penuh' : undefined }));
      return;
    }
    if (req.method === 'GET' && req.url === '/api/mata-kuliah') {
      const terisi = fs.existsSync(process.env.FAIL_FILE) ? 3 : (winnerNim ? 1 : 0);
      res.writeHead(200, { 'content-type': 'application/json' });
      res.end(JSON.stringify([{ id_kelas: 'ktraceunit', kapasitas: 1, terisi }]));
      return;
    }
    if (req.method === 'GET' && req.url.startsWith('/api/krs/cetak/')) {
      const nim = decodeURIComponent(req.url.slice('/api/krs/cetak/'.length));
      const ownsClass = fs.existsSync(process.env.FAIL_FILE) || nim === winnerNim;
      res.writeHead(200, { 'content-type': 'application/json' });
      res.end(JSON.stringify({ nim, items: ownsClass ? ['ktraceunit'] : [] }));
      return;
    }
    res.writeHead(404).end();
  });
});
server.listen(port, '127.0.0.1');
NODE
SERVER_PID=$!

start_barrier() {
  RACE_BARRIER_PORT=$((PORT + 1)) RACE_BARRIER_PARTICIPANTS=3 RACE_BARRIER_RUN_ID="$RUN_ID" RACE_BARRIER_TOKEN="$TOKEN" \
    node "$ROOT/scripts/race_barrier_server.js" >"$TMP/barrier.log" 2>&1 &
  BARRIER_PID=$!
  for _ in $(seq 1 50); do
    if node -e "fetch('http://127.0.0.1:$((PORT + 1))/healthz').then(r=>process.exit(r.status===200?0:1)).catch(()=>process.exit(1))"; then return; fi
    sleep 0.1
  done
  echo 'race barrier did not start' >&2
  return 1
}

for _ in $(seq 1 50); do
  if node -e "fetch('http://127.0.0.1:$PORT/health').then(()=>process.exit(0)).catch(()=>process.exit(1))"; then break; fi
  sleep 0.1
done

run_k6() {
  env BASE_URL="http://127.0.0.1:$PORT" RACE_USERS_FILE="$TMP/users.json" RACE_CLASS_ID=ktraceunit RACE_RUN_ID="$RUN_ID" \
    RACE_BARRIER_URL="http://127.0.0.1:$((PORT + 1))/wait" RACE_BARRIER_TOKEN="$TOKEN" \
    OUTPUT_JSON="$1" "$K6" run "$ROOT/scripts/krs_race_test.js"
}

start_barrier
if ! run_k6 "$TMP/race.json" >"$TMP/race.log" 2>&1; then
  tail -n 30 "$TMP/race.log" >&2
  exit 1
fi
node - "$TMP/race.json" <<'NODE'
const fs = require('node:fs');
const report = JSON.parse(fs.readFileSync(process.argv[2], 'utf8'));
if (report.summary.success_count !== 1) throw new Error('race success count is not one');
if (report.summary.conflict_count !== 2) throw new Error('race conflict count is not two');
if (report.summary.race_check_passed !== true) throw new Error('race HTTP and DB checks did not pass');
if (report.summary.db_krs_item_count !== 1 || report.summary.db_class_terisi !== 1 || report.summary.db_class_capacity !== 1) throw new Error('DB final state was not recorded correctly');
const serialized = JSON.stringify(report);
if (serialized.includes('secretpass') || serialized.includes('SECRET_TOKEN')) throw new Error('race output leaked credentials');
NODE

kill "$BARRIER_PID"
wait "$BARRIER_PID" 2>/dev/null || true
start_barrier
touch "$TMP/fail-mode"
if run_k6 "$TMP/fail.json" >"$TMP/fail.log" 2>&1; then
  echo 'invalid race outcome unexpectedly passed thresholds' >&2
  exit 1
fi
node - "$TMP/fail.json" <<'NODE'
const fs = require('node:fs');
const report = JSON.parse(fs.readFileSync(process.argv[2], 'utf8'));
if (report.summary.success_count !== 3) throw new Error('stub failure did not create duplicate success');
if (report.summary.race_check_passed !== false) throw new Error('invalid race outcome passed summary check');
if (report.summary.db_verification_passed !== false) throw new Error('invalid DB state passed verification');
NODE

echo 'krs_race_test smoke passed'
