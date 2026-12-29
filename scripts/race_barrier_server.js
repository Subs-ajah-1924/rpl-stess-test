const http = require('node:http');

const port = Number(process.env.RACE_BARRIER_PORT || 0);
const participants = Number(process.env.RACE_BARRIER_PARTICIPANTS || 0);
const runId = process.env.RACE_BARRIER_RUN_ID;
const token = process.env.RACE_BARRIER_TOKEN;
const timeoutMs = Number(process.env.RACE_BARRIER_TIMEOUT_MS || 30000);

if (!Number.isInteger(port) || port < 1 || port > 65535) throw new Error('RACE_BARRIER_PORT invalid');
if (!Number.isInteger(participants) || participants < 2 || participants > 1000) throw new Error('RACE_BARRIER_PARTICIPANTS invalid');
if (!runId || !token) throw new Error('RACE_BARRIER_RUN_ID and RACE_BARRIER_TOKEN are required');

const phases = new Map();
function send(res, status, body) {
  res.writeHead(status, { 'content-type': 'application/json', 'cache-control': 'no-store' });
  res.end(JSON.stringify(body));
}

const server = http.createServer((req, res) => {
  if (req.method === 'GET' && req.url === '/healthz') return send(res, 200, { status: 'ok' });
  if (req.method !== 'POST' || req.url !== '/wait') return send(res, 404, { error: 'not found' });
  if (req.headers.authorization !== `Bearer ${token}`) return send(res, 403, { error: 'forbidden' });

  let body = '';
  req.on('data', (chunk) => {
    body += chunk;
    if (body.length > 4096) req.destroy();
  });
  req.on('end', () => {
    let payload;
    try { payload = JSON.parse(body); } catch { return send(res, 400, { error: 'invalid JSON' }); }
    if (payload.run_id !== runId || !['ready', 'finished'].includes(payload.phase) || typeof payload.nim !== 'string') {
      return send(res, 400, { error: 'invalid barrier request' });
    }
    const key = payload.phase;
    let phase = phases.get(key);
    if (!phase) {
      phase = { participants: new Set(), waiters: [], released: false };
      phases.set(key, phase);
      setTimeout(() => {
        if (!phase.released) {
          phase.released = true;
          for (const waiter of phase.waiters) send(waiter, 504, { error: 'barrier timed out' });
          phase.waiters = [];
        }
      }, timeoutMs).unref();
    }
    if (phase.released || phase.participants.has(payload.nim)) return send(res, 409, { error: 'duplicate or closed barrier participant' });
    phase.participants.add(payload.nim);
    phase.waiters.push(res);
    if (phase.participants.size === participants) {
      phase.released = true;
      for (const waiter of phase.waiters) send(waiter, 200, { released: true, phase: key });
      phase.waiters = [];
    }
  });
});

server.listen(port, '127.0.0.1');
