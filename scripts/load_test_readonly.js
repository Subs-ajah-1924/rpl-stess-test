import http from 'k6/http';
import { check, sleep } from 'k6';
import { Counter, Rate, Trend } from 'k6/metrics';

const endpoints = [
  { name: 'homepage', path: '/', valid: (response) => Boolean(response.body && response.body.length > 0) },
  { name: 'catalog', path: '/api/mata-kuliah', valid: (response) => {
    try {
      return Array.isArray(response.json());
    } catch (_) {
      return false;
    }
  } },
  { name: 'health', path: '/health', valid: (response) => {
    try {
      const body = response.json();
      return body.status === 'ok' && body.database === 'ok';
    } catch (_) {
      return false;
    }
  } },
];

const baseURL = (__ENV.BASE_URL || 'https://test-rpl-pateguh.indonesiacentral.cloudapp.azure.com').replace(/\/$/, '');
const testMode = __ENV.TEST_MODE || 'rate';
const duration = __ENV.DURATION || '10s';
const outputPath = __ENV.OUTPUT_JSON || `readonly-load-${new Date().toISOString().replace(/[:.]/g, '-')}.json`;
const targetRps = Number(__ENV.TARGET_RPS || 15);
const vus = Number(__ENV.VUS || 10);
const maxVUs = Number(__ENV.MAX_VUS || 1000);

if (!['rate', 'vus'].includes(testMode)) throw new Error('TEST_MODE must be rate or vus');
if (testMode === 'rate' && (!Number.isInteger(targetRps) || targetRps < endpoints.length)) {
  throw new Error(`TARGET_RPS must be an integer >= ${endpoints.length}`);
}
if (testMode === 'vus' && (!Number.isInteger(vus) || vus < 1)) throw new Error('VUS must be a positive integer');
if (!Number.isInteger(maxVUs) || maxVUs < 1) throw new Error('MAX_VUS must be a positive integer');

const checkPassRate = new Rate('readonly_check_pass_rate');
const endpointMetrics = Object.fromEntries(endpoints.map(({ name }) => [name, {
  requests: new Counter(`readonly_${name}_requests`),
  failures: new Rate(`readonly_${name}_failures`),
  checkPass: new Rate(`readonly_${name}_check_pass_rate`),
  latency: new Trend(`readonly_${name}_latency`, true),
}]));

function getEndpoint(endpoint) {
  const response = http.get(`${baseURL}${endpoint.path}`, {
    tags: { endpoint: endpoint.name },
    timeout: '10s',
  });
  const passed = check(response, {
    [`${endpoint.name}: status is 200`]: (res) => res.status === 200,
    [`${endpoint.name}: payload is valid`]: endpoint.valid,
  });
  checkPassRate.add(passed, { endpoint: endpoint.name });
  endpointMetrics[endpoint.name].requests.add(1);
  endpointMetrics[endpoint.name].failures.add(response.status < 200 || response.status >= 400);
  endpointMetrics[endpoint.name].checkPass.add(passed);
  endpointMetrics[endpoint.name].latency.add(response.timings.duration);
}

const scenarios = {};
const thresholds = {
  http_req_duration: ['p(95)<=2000'],
  http_req_failed: ['rate<0.01'],
  readonly_check_pass_rate: ['rate>0.99'],
};

if (testMode === 'rate') {
  const baseRate = Math.floor(targetRps / endpoints.length);
  const remainder = targetRps % endpoints.length;
  endpoints.forEach((endpoint, index) => {
    const rate = baseRate + (index < remainder ? 1 : 0);
    scenarios[`rate_${endpoint.name}`] = {
      executor: 'constant-arrival-rate',
      exec: endpoint.name,
      rate,
      timeUnit: '1s',
      duration,
      preAllocatedVUs: Math.min(maxVUs, Math.max(1, rate)),
      maxVUs,
      gracefulStop: '5s',
    };
  });
  thresholds.dropped_iterations = ['count==0'];
} else {
  scenarios.vus = {
    executor: 'constant-vus',
    exec: 'vuWorkload',
    vus,
    duration,
    gracefulStop: '5s',
  };
}

export const options = { scenarios, thresholds };

export function homepage() { getEndpoint(endpoints[0]); }
export function catalog() { getEndpoint(endpoints[1]); }
export function health() { getEndpoint(endpoints[2]); }

export function vuWorkload() {
  getEndpoint(endpoints[(__VU + __ITER) % endpoints.length]);
  sleep(1);
}

export function handleSummary(data) {
  const metrics = data.metrics;
  const checkFailureRate = metrics.readonly_check_pass_rate?.values?.rate;
  const perEndpoint = Object.fromEntries(endpoints.map(({ name }) => {
    const latency = metrics[`readonly_${name}_latency`]?.values ?? {};
    const requests = metrics[`readonly_${name}_requests`]?.values ?? {};
    const failures = metrics[`readonly_${name}_failures`]?.values ?? {};
    const checks = metrics[`readonly_${name}_check_pass_rate`]?.values ?? {};
    return [name, {
      request_count: requests.count ?? 0,
      p95_ms: latency['p(95)'] ?? null,
      error_rate: failures.rate ?? null,
      check_failure_rate: checks.rate == null ? null : 1 - checks.rate,
    }];
  }));
  const summary = {
    p95_ms: metrics.http_req_duration?.values?.['p(95)'] ?? null,
    http_rps: metrics.http_reqs?.values?.rate ?? 0,
    http_request_count: metrics.http_reqs?.values?.count ?? 0,
    error_rate: metrics.http_req_failed?.values?.rate ?? 0,
    check_failure_rate: checkFailureRate == null ? null : 1 - checkFailureRate,
    dropped_iterations: metrics.dropped_iterations?.values?.count ?? 0,
  };
  const metadata = {
    generated_at: new Date().toISOString(),
    duration_ms: data.state.testRunDurationMs,
    base_url: baseURL,
    test_mode: testMode,
    target_rps: testMode === 'rate' ? targetRps : null,
    vus: testMode === 'vus' ? vus : null,
    duration,
    environment: __ENV.ENVIRONMENT || 'unspecified',
    commit: __ENV.COMMIT || 'unspecified',
    vm_size: __ENV.VM_SIZE || 'unspecified',
    workers: __ENV.WORKERS || 'unspecified',
    db_config: __ENV.DB_CONFIG ? 'provided (value omitted)' : 'unspecified',
    output_json: outputPath,
  };
  const report = { metadata, summary, metrics: { per_endpoint: perEndpoint } };
  return {
    [outputPath]: JSON.stringify(report, null, 2),
    stdout: [
      `p95=${summary.p95_ms ?? 'n/a'} ms`,
      `http_rps=${summary.http_rps}`,
      `error_rate=${summary.error_rate}`,
      `check_failure_rate=${summary.check_failure_rate ?? 'n/a'}`,
      `dropped_iterations=${summary.dropped_iterations}`,
      ...Object.entries(perEndpoint).map(([name, result]) => `${name}_requests=${result.request_count} p95=${result.p95_ms ?? 'n/a'} ms error_rate=${result.error_rate ?? 'n/a'}`),
      `summary=${outputPath}`,
      '',
    ].join('\n'),
  };
}
