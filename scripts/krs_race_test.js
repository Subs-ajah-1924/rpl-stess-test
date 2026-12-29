import http from 'k6/http';
import { check } from 'k6';
import { Counter, Gauge, Rate, Trend } from 'k6/metrics';

const baseURL = (__ENV.BASE_URL || 'https://test-rpl-pateguh.indonesiacentral.cloudapp.azure.com').replace(/\/$/, '');
const credentialsPath = __ENV.RACE_USERS_FILE;
const classId = __ENV.RACE_CLASS_ID;
const runId = __ENV.RACE_RUN_ID;
const barrierURL = __ENV.RACE_BARRIER_URL;
const barrierToken = __ENV.RACE_BARRIER_TOKEN;
const outputPath = __ENV.OUTPUT_JSON || `krs-race-${new Date().toISOString().replace(/[:.]/g, '-')}.json`;

if (!credentialsPath) throw new Error('RACE_USERS_FILE is required');
if (!classId || !/^[A-Za-z0-9_-]{4,32}$/.test(classId)) throw new Error('RACE_CLASS_ID is invalid');
if (!runId || !barrierURL || !barrierToken) throw new Error('RACE_RUN_ID, RACE_BARRIER_URL, and RACE_BARRIER_TOKEN are required');

let users;
try {
  users = JSON.parse(open(credentialsPath));
} catch (_) {
  throw new Error('RACE_USERS_FILE must contain valid JSON credentials');
}
if (!Array.isArray(users) || users.length < 2 || users.length > 1000) {
  throw new Error('RACE_USERS_FILE must contain 2-1000 users');
}
const seenNims = new Set();
for (const user of users) {
  if (!user || typeof user.nim !== 'string' || typeof user.password !== 'string' || !user.password) {
    throw new Error('RACE_USERS_FILE contains invalid user entries');
  }
  if (seenNims.has(user.nim)) throw new Error('RACE_USERS_FILE contains duplicate user IDs');
  seenNims.add(user.nim);
}

const successCount = new Counter('race_success_count');
const conflictCount = new Counter('race_conflict_count');
const unexpectedCount = new Counter('race_unexpected_count');
const requestCount = new Counter('race_request_count');
const responsePassRate = new Rate('race_response_pass_rate');
const dbVerificationRate = new Rate('race_db_verification_pass_rate');
const dbItemCount = new Gauge('race_db_krs_item_count');
const dbClassFilled = new Gauge('race_db_class_terisi');
const dbClassCapacity = new Gauge('race_db_class_capacity');
const barrierLatency = new Trend('race_barrier_latency', true);

http.setResponseCallback(http.expectedStatuses(200, 201, 409));

export const options = {
  setupTimeout: '2m',
  scenarios: {
    race: {
      executor: 'per-vu-iterations',
      vus: users.length,
      iterations: 1,
      maxDuration: '30s',
      gracefulStop: '5s',
    },
  },
  thresholds: {
    http_req_duration: ['p(95)<=2000'],
    http_req_failed: ['rate<0.01'],
    race_response_pass_rate: ['rate==1'],
    race_success_count: ['count==1'],
    race_conflict_count: [`count==${users.length - 1}`],
    race_unexpected_count: ['count==0'],
    race_request_count: [`count==${users.length}`],
    race_db_verification_pass_rate: ['rate==1'],
  },
};

export function setup() {
  const accounts = [];
  for (const user of users) {
    const response = http.post(
      `${baseURL}/api/auth/login`,
      JSON.stringify({ id_user: user.nim, password: user.password }),
      { headers: { 'Content-Type': 'application/json' }, tags: { phase: 'setup_login' }, timeout: '10s' },
    );
    if (response.status !== 200) throw new Error('race setup login failed');
    let token;
    try {
      token = response.json().access_token;
    } catch (_) {
      throw new Error('race setup login returned invalid response');
    }
    if (typeof token !== 'string' || token.length === 0) throw new Error('race setup login returned no token');
    accounts.push({ nim: user.nim, token });
  }
  return { accounts };
}

export default function (data) {
  const account = data.accounts[__VU - 1];
  if (!account) throw new Error('race setup account missing');
  const ready = http.post(barrierURL, JSON.stringify({ run_id: runId, phase: 'ready', nim: account.nim }), {
    headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${barrierToken}` },
    tags: { phase: 'barrier_ready' }, timeout: '40s',
  });
  barrierLatency.add(ready.timings.duration);
  check(ready, { 'all race students reached barrier': (res) => res.status === 200 });
  if (ready.status !== 200) {
    unexpectedCount.add(1);
    responsePassRate.add(false);
    return;
  }
  const response = http.post(
    `${baseURL}/api/krs/isi`,
    JSON.stringify({ nim: account.nim, id_kelas: classId }),
    {
      headers: {
        'Content-Type': 'application/json',
        Authorization: `Bearer ${account.token}`,
      },
      tags: { phase: 'race_request' },
      timeout: '10s',
    },
  );
  requestCount.add(1);
  const expected = response.status === 201 || response.status === 409;
  check(response, { 'KRS race response is 201 or 409': () => expected });
  responsePassRate.add(expected);
  if (response.status === 201) successCount.add(1);
  else if (response.status === 409) conflictCount.add(1);
  else unexpectedCount.add(1);

  const finished = http.post(barrierURL, JSON.stringify({ run_id: runId, phase: 'finished', nim: account.nim }), {
    headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${barrierToken}` },
    tags: { phase: 'barrier_finished' }, timeout: '40s',
  });
  if (finished.status !== 200) {
    unexpectedCount.add(1);
    return;
  }
  if (__VU === 1) {
    let dbPassed = false;
    let itemCount = 0;
    let classCapacity = null;
    let classFilled = null;
    try {
      const catalog = http.get(`${baseURL}/api/mata-kuliah`, { tags: { phase: 'db_verify_catalog' }, timeout: '10s' });
      const kelas = catalog.json().find((entry) => entry.id_kelas === classId);
      if (catalog.status !== 200 || !kelas) throw new Error('class missing');
      classCapacity = kelas.kapasitas;
      classFilled = kelas.terisi;
      for (const student of data.accounts) {
        const krs = http.get(`${baseURL}/api/krs/cetak/${encodeURIComponent(student.nim)}`, {
          headers: { Authorization: `Bearer ${student.token}` },
          tags: { phase: 'db_verify_krs' }, timeout: '10s',
        });
        if (krs.status !== 200) throw new Error('KRS verification failed');
        const studentKrs = krs.json();
        if (!Array.isArray(studentKrs.items)) throw new Error('KRS response invalid');
        itemCount += studentKrs.items.filter((item) => item === classId).length;
      }
      dbPassed = itemCount === 1 && classFilled === 1 && classCapacity === 1 && classFilled <= classCapacity;
    } catch (_) {
      dbPassed = false;
    }
    dbItemCount.add(itemCount);
    if (classFilled !== null) dbClassFilled.add(classFilled);
    if (classCapacity !== null) dbClassCapacity.add(classCapacity);
    dbVerificationRate.add(dbPassed);
  }
}

export function handleSummary(data) {
  const metrics = data.metrics;
  const successes = metrics.race_success_count?.values?.count ?? 0;
  const conflicts = metrics.race_conflict_count?.values?.count ?? 0;
  const unexpected = metrics.race_unexpected_count?.values?.count ?? 0;
  const requests = metrics.race_request_count?.values?.count ?? 0;
  const dbPassed = metrics.race_db_verification_pass_rate?.values?.rate === 1;
  const verifiedItemCount = metrics.race_db_krs_item_count?.values?.value ?? null;
  const verifiedClassFilled = metrics.race_db_class_terisi?.values?.value ?? null;
  const verifiedClassCapacity = metrics.race_db_class_capacity?.values?.value ?? null;
  const racePassed = successes === 1 && conflicts === users.length - 1 && unexpected === 0 && requests === users.length && dbPassed;
  const summary = {
    p95_ms: metrics.http_req_duration?.values?.['p(95)'] ?? null,
    http_rps: metrics.http_reqs?.values?.rate ?? 0,
    http_request_count: metrics.http_reqs?.values?.count ?? 0,
    error_rate: metrics.http_req_failed?.values?.rate ?? 0,
    success_count: successes,
    conflict_count: conflicts,
    unexpected_count: unexpected,
    race_request_count: requests,
    expected_students: users.length,
    race_check_passed: racePassed,
    db_verification_passed: dbPassed,
    db_krs_item_count: verifiedItemCount,
    db_class_terisi: verifiedClassFilled,
    db_class_capacity: verifiedClassCapacity,
  };
  const report = {
    metadata: {
      generated_at: new Date().toISOString(),
      duration_ms: data.state.testRunDurationMs,
      base_url: baseURL,
      race_class_id: classId,
      environment: __ENV.ENVIRONMENT || 'unspecified',
      commit: __ENV.COMMIT || 'unspecified',
      vm_size: __ENV.VM_SIZE || 'unspecified',
      workers: __ENV.WORKERS || 'unspecified',
      output_json: outputPath,
    },
    summary,
  };
  return {
    [outputPath]: JSON.stringify(report, null, 2),
    stdout: [
      `p95=${summary.p95_ms ?? 'n/a'} ms`,
      `http_rps=${summary.http_rps}`,
      `error_rate=${summary.error_rate}`,
      `success_count=${successes}`,
      `conflict_count=${conflicts}`,
      `unexpected_count=${unexpected}`,
      `race_check_passed=${racePassed}`,
      `summary=${outputPath}`,
      '',
    ].join('\n'),
  };
}
