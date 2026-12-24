import http from 'k6/http';
import { check } from 'k6';
import { Counter, Rate } from 'k6/metrics';

const baseURL = (__ENV.BASE_URL || 'http://127.0.0.1:8000').replace(/\/$/, '');
const iterations = Number(__ENV.BENCH_ITERATIONS || 100);
const duration = __ENV.DURATION || '30s';
const rate = Number(__ENV.RATE || 20);
const vus = Number(__ENV.VUS || 10);
const token = __ENV.BENCHMARK_TOKEN || '';

const monoErrors = new Rate('monolithic_error_rate');
const modularErrors = new Rate('modular_error_rate');
const monoRequests = new Counter('monolithic_requests');
const modularRequests = new Counter('modular_requests');

export const options = {
  scenarios: {
    monolithic: {
      executor: 'constant-arrival-rate',
      exec: 'monolithic',
      rate,
      timeUnit: '1s',
      duration,
      preAllocatedVUs: vus,
      maxVUs: Math.max(vus, Number(__ENV.MAX_VUS || vus * 3)),
      tags: { variant: 'monolithic' }
    },
    modular: {
      executor: 'constant-arrival-rate',
      exec: 'modular',
      rate,
      timeUnit: '1s',
      duration,
      preAllocatedVUs: vus,
      maxVUs: Math.max(vus, Number(__ENV.MAX_VUS || vus * 3)),
      tags: { variant: 'modular' }
    }
  },
  thresholds: {
    'http_req_duration{variant:monolithic}': ['p(95)<2000'],
    'http_req_duration{variant:modular}': ['p(95)<2000'],
    monolithic_error_rate: ['rate<0.01'],
    modular_error_rate: ['rate<0.01']
  }
};

function run(path, variant, errorMetric, requestCounter) {
  const headers = { 'Content-Type': 'application/json' };
  if (token) headers.Authorization = `Bearer ${token}`;
  const response = http.post(
    `${baseURL}/api/benchmark/${path}`,
    JSON.stringify({ iterations }),
    { headers, tags: { variant } }
  );
  const ok = check(response, {
    [`${variant} status is 200`]: r => r.status === 200,
    [`${variant} result count is positive`]: r => {
      try { return r.status === 200 && r.json('result_count') > 0; }
      catch (e) { return false; }
    }
  });
  errorMetric.add(!ok, { variant });
  requestCounter.add(1, { variant });
}

export function monolithic() {
  run('monolithic', 'monolithic', monoErrors, monoRequests);
}

export function modular() {
  run('modular', 'modular', modularErrors, modularRequests);
}

export function handleSummary(data) {
  const summary = {
    metadata: {
      environment: __ENV.ENVIRONMENT || 'unspecified',
      commit: __ENV.COMMIT || 'unspecified',
      workers: __ENV.WORKERS || 'unspecified',
      db_config: __ENV.DB_CONFIG || 'unspecified',
      base_url: baseURL,
      duration,
      rate_per_variant: rate,
      iterations_per_request: iterations,
      vus_per_variant: vus
    },
    metrics: data.metrics
  };
  return {
    stdout: JSON.stringify(summary, null, 2) + '\n',
    'benchmark-summary.json': JSON.stringify(summary, null, 2) + '\n'
  };
}
