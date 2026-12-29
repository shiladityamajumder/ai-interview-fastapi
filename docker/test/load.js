// Measures the production stack, one kind of request at a time. See test.env for the commands.
import http from 'k6/http';
import { check, fail, sleep } from 'k6';

const API = 'https://localhost/api/v1';
const SECONDS = 12;
const NAMES = ['jobs', 'me', 'create', 'ranking'];

const scenarios = {};
const thresholds = { checks: ['rate==1'] };
NAMES.forEach((name, i) => {
  scenarios[name] = {
    executor: 'constant-vus',
    exec: name,
    vus: 16,
    duration: `${SECONDS}s`,
    startTime: `${i * (SECONDS + 1)}s`,
    gracefulStop: '1s',
  };
  // A threshold makes k6 report each scenario separately.
  thresholds[`http_req_duration{scenario:${name}}`] = ['p(95)<1000'];
  thresholds[`http_reqs{scenario:${name}}`] = ['count>0'];
});

export const options = {
  scenarios,
  thresholds,
  insecureSkipTLSVerify: true,
  summaryTrendStats: ['med', 'p(95)', 'p(99)'],
};

const JOB = { title: 'Load test', description: 'x'.repeat(500), skills: ['Python', 'SQL'] };
const as = (token) => ({
  headers: { 'Content-Type': 'application/json', ...(token && { Authorization: `Bearer ${token}` }) },
});
const post = (path, body, token) => http.post(`${API}${path}`, JSON.stringify(body), as(token));

export function setup() {
  const email = `load-${Date.now()}@example.com`;
  post('/auth/code', { email });
  let subject;
  for (let i = 0; i < 40 && !subject; i++) {
    sleep(0.5);
    subject = http.get(`http://mail:8025/api/v1/search?query=to:${email}`).json('messages.0.Subject');
  }
  const [code] = (subject || '').match(/\d{6}/) || fail('No email');
  const token = post('/auth/session', { email, code }).json('token');
  post('/company', { name: 'Load test' }, token);
  return { token, job: post('/jobs', JOB, token).json('id') };
}

const succeeds = (response, status) => check(response, { 'expected status': (r) => r.status === status });

export function jobs() {
  succeeds(http.get(`${API}/jobs`), 200);
}
export function me({ token }) {
  succeeds(http.get(`${API}/me`, as(token)), 200);
}
export function create({ token }) {
  succeeds(post('/jobs', JOB, token), 201);
}
export function ranking({ token, job }) {
  succeeds(http.get(`${API}/jobs/${job}/candidates`, as(token)), 200);
}

export function handleSummary({ metrics }) {
  const cell = (value) => String(value).padStart(10);
  const lines = NAMES.map((name) => {
    const time = metrics[`http_req_duration{scenario:${name}}`].values;
    const rate = metrics[`http_reqs{scenario:${name}}`].values.count / SECONDS;
    return name.padEnd(8) + [rate, time.med, time['p(95)'], time['p(99)']].map((v) => cell(Math.round(v))).join('');
  });
  const failed = metrics.checks.values.fails;
  const header = 'request ' + ['per sec', 'median ms', 'p95 ms', 'p99 ms'].map(cell).join('');
  return { stdout: [header, ...lines, `failed requests: ${failed}`, ''].join('\n') };
}
