import http from "k6/http";
import { check, sleep } from "k6";
import { Counter, Rate, Trend } from "k6/metrics";

const BASE_URL = __ENV.BASE_URL || "http://127.0.0.1:8010";
const DATASET_SIZE = Number(__ENV.DATASET_SIZE || 200);
const DB_TYPE = __ENV.DB_TYPE || "sqlite_file_isolated";
const MACHINE_INFO = __ENV.MACHINE_INFO || "local";

// Per-endpoint metrics
const healthTrend = new Trend("ep_health_duration", true);
const healthReqs = new Counter("ep_health_reqs");
const healthErr = new Rate("ep_health_err");

const analyticsTrend = new Trend("ep_analytics_duration", true);
const analyticsReqs = new Counter("ep_analytics_reqs");
const analyticsErr = new Rate("ep_analytics_err");

const paymentsTrend = new Trend("ep_payments_duration", true);
const paymentsReqs = new Counter("ep_payments_reqs");
const paymentsErr = new Rate("ep_payments_err");

const exceptionsTrend = new Trend("ep_exceptions_duration", true);
const exceptionsReqs = new Counter("ep_exceptions_reqs");
const exceptionsErr = new Rate("ep_exceptions_err");

const investigationsTrend = new Trend("ep_investigations_duration", true);
const investigationsReqs = new Counter("ep_investigations_reqs");
const investigationsErr = new Rate("ep_investigations_err");

const reconTrend = new Trend("ep_recon_run_duration", true);
const reconReqs = new Counter("ep_recon_run_reqs");
const reconErr = new Rate("ep_recon_run_err");

export const options = {
  scenarios: {
    // Scenario A: Health endpoint with staged concurrency (1 -> 5 -> 10 VUs)
    health_check: {
      executor: "ramping-vus",
      exec: "runHealth",
      startTime: "0s",
      startVUs: 1,
      stages: [
        { duration: "4s", target: 1 },
        { duration: "5s", target: 5 },
        { duration: "5s", target: 10 },
        { duration: "2s", target: 0 },
      ],
    },
    // Scenario B: Read-heavy endpoints with staged concurrency (1 -> 5 -> 10 VUs)
    read_heavy_operations: {
      executor: "ramping-vus",
      exec: "runReadHeavy",
      startTime: "17s",
      startVUs: 1,
      stages: [
        { duration: "5s", target: 1 },
        { duration: "6s", target: 5 },
        { duration: "6s", target: 10 },
        { duration: "2s", target: 0 },
      ],
    },
    // Scenario C: Controlled reconciliation run creation (3 sequential iterations)
    reconciliation_creation: {
      executor: "shared-iterations",
      exec: "runReconciliationCreate",
      startTime: "37s",
      vus: 1,
      iterations: 3,
      maxDuration: "30s",
    },
  },
  thresholds: {
    // Diagnostic targets only — not claims of production capacity
    http_req_failed: ["rate<0.01"],
    "http_req_duration{scenario:health_check}": ["p(95)<50"],
    "http_req_duration{scenario:read_heavy_operations}": ["p(95)<250"],
    "http_req_duration{scenario:reconciliation_creation}": ["p(95)<2000"],
  },
  summaryTrendStats: ["avg", "min", "med", "p(90)", "p(95)", "p(99)", "max"],
};

export function runHealth() {
  const res = http.get(`${BASE_URL}/health`);
  const ok = check(res, { "health status 200": (r) => r.status === 200 });
  healthTrend.add(res.timings.duration);
  healthReqs.add(1);
  healthErr.add(!ok);
  sleep(0.05);
}

export function runReadHeavy() {
  // 1. Analytics overview
  let res = http.get(`${BASE_URL}/api/v1/analytics/overview`);
  let ok = check(res, { "analytics status 200": (r) => r.status === 200 });
  analyticsTrend.add(res.timings.duration);
  analyticsReqs.add(1);
  analyticsErr.add(!ok);

  // 2. Payments listing (paginated)
  res = http.get(`${BASE_URL}/api/v1/payments?offset=0&limit=20`);
  ok = check(res, { "payments status 200": (r) => r.status === 200 });
  paymentsTrend.add(res.timings.duration);
  paymentsReqs.add(1);
  paymentsErr.add(!ok);

  // 3. Exceptions listing (paginated)
  res = http.get(`${BASE_URL}/api/v1/exceptions?offset=0&limit=20`);
  ok = check(res, { "exceptions status 200": (r) => r.status === 200 });
  exceptionsTrend.add(res.timings.duration);
  exceptionsReqs.add(1);
  exceptionsErr.add(!ok);

  // 4. Investigations listing (paginated)
  res = http.get(`${BASE_URL}/api/v1/investigations?offset=0&limit=20`);
  ok = check(res, { "investigations status 200": (r) => r.status === 200 });
  investigationsTrend.add(res.timings.duration);
  investigationsReqs.add(1);
  investigationsErr.add(!ok);

  sleep(0.05);
}

export function runReconciliationCreate() {
  const res = http.post(`${BASE_URL}/api/v1/reconciliation/runs`, null, {
    headers: { "Content-Type": "application/json" },
  });
  const ok = check(res, { "recon run status 201": (r) => r.status === 201 });
  reconTrend.add(res.timings.duration);
  reconReqs.add(1);
  reconErr.add(!ok);
  sleep(0.2);
}

function summarizeEndpoint(data, label, trendKey, reqsKey, errKey) {
  const t = data.metrics[trendKey]?.values || {};
  const c = data.metrics[reqsKey]?.values || {};
  const e = data.metrics[errKey]?.values || {};
  const count = c.count || 0;
  const errRate = e.rate || 0;
  const failed = Math.round(count * errRate);
  return {
    endpoint: label,
    requests: count,
    succeeded: count - failed,
    failed,
    error_rate: Number(errRate.toFixed(6)),
    p50_ms: Number((t.med || 0).toFixed(3)),
    p95_ms: Number((t["p(95)"] || 0).toFixed(3)),
    p99_ms: Number((t["p(99)"] || 0).toFixed(3)),
    avg_ms: Number((t.avg || 0).toFixed(3)),
  };
}

export function handleSummary(data) {
  const totalReqs = data.metrics.http_reqs?.values?.count || 0;
  const rps = data.metrics.http_reqs?.values?.rate || 0;
  const failRate = data.metrics.http_req_failed?.values?.rate || 0;
  const durationMs = data.state?.testRunDurationMs || 0;

  const summary = {
    benchmark: "k6_api_load_test",
    generated_at: new Date().toISOString(),
    environment: {
      base_url: BASE_URL,
      database_type: DB_TYPE,
      dataset_size: DATASET_SIZE,
      virtual_users_profile: "staged 1 -> 5 -> 10 VUs (Scenarios A & B), 1 VU / 3 iters (Scenario C)",
      test_duration_ms: Math.round(durationMs),
      machine: MACHINE_INFO,
      auth_note: "No authentication required on these 6 routes in current app; X-Operator-Id applies only to PATCH /investigations/{id}/review.",
    },
    overall: {
      total_requests: totalReqs,
      requests_per_sec: Number(rps.toFixed(2)),
      http_error_rate: Number(failRate.toFixed(6)),
      p50_ms: Number((data.metrics.http_req_duration?.values?.med || 0).toFixed(3)),
      p95_ms: Number((data.metrics.http_req_duration?.values?.["p(95)"] || 0).toFixed(3)),
      p99_ms: Number((data.metrics.http_req_duration?.values?.["p(99)"] || 0).toFixed(3)),
    },
    endpoints: [
      summarizeEndpoint(data, "GET /health", "ep_health_duration", "ep_health_reqs", "ep_health_err"),
      summarizeEndpoint(data, "GET /api/v1/analytics/overview", "ep_analytics_duration", "ep_analytics_reqs", "ep_analytics_err"),
      summarizeEndpoint(data, "GET /api/v1/payments", "ep_payments_duration", "ep_payments_reqs", "ep_payments_err"),
      summarizeEndpoint(data, "GET /api/v1/exceptions", "ep_exceptions_duration", "ep_exceptions_reqs", "ep_exceptions_err"),
      summarizeEndpoint(data, "GET /api/v1/investigations", "ep_investigations_duration", "ep_investigations_reqs", "ep_investigations_err"),
      summarizeEndpoint(data, "POST /api/v1/reconciliation/runs", "ep_recon_run_duration", "ep_recon_run_reqs", "ep_recon_run_err"),
    ],
    thresholds: data.root_group ? undefined : undefined,
  };

  return {
    "benchmarks/results/k6_summary.json": JSON.stringify(summary, null, 2),
  };
}
