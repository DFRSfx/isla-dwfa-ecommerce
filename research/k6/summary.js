// Carga em taxa de chegada constante no endpoint de resumo · constant arrival rate load.
//
// Dois cenários seguidos: "warmup" (ignorado na análise) e "measure". Cada iteração faz
// exatamente um pedido, por isso iterações/s = pedidos/s oferecidos.
// Two back-to-back scenarios: "warmup" (ignored in the analysis) and "measure". Each
// iteration makes exactly one request, so iterations/s = offered requests/s.
//
// Variáveis · env vars:
//   BASE_URL     default http://localhost:8000
//   RATE         pedidos/s oferecidos · offered requests/s (default 10)
//   WARMUP       duração do aquecimento · warmup duration (default 30s)
//   DURATION     duração da medição · measurement duration (default 120s)
//   PRODUCTS     n.º de produtos do seed · seeded products (default 1000)
//   FIRST_ID     primeiro id de produto (o run.py lê-o da BD) · first product id (default 1)
//   MAX_VUS      default RATE × 15 (timeout de 10 s + margem · 10 s timeout + margin)
//   LABEL        identifica a execução · run label (default "summary")
//   RESULTS_DIR  pasta dos resultados · results folder (default results)
//   OUT          ficheiro JSON do resumo · summary JSON file (default RESULTS_DIR/LABEL.json)

import http from 'k6/http';
import exec from 'k6/execution';
import { Counter, Trend } from 'k6/metrics';

const BASE_URL = __ENV.BASE_URL || 'http://localhost:8000';
const RATE = parseInt(__ENV.RATE || '10', 10);
const WARMUP = __ENV.WARMUP || '30s';
const DURATION = __ENV.DURATION || '120s';
const PRODUCTS = parseInt(__ENV.PRODUCTS || '1000', 10);
const FIRST_ID = parseInt(__ENV.FIRST_ID || '1', 10);
const MAX_VUS = parseInt(__ENV.MAX_VUS || String(RATE * 15), 10);

// rᵢ = duração do pedido − upstream_ms, por pedido concluído · per completed request
const addedLatency = new Trend('added_latency_ms', true);
const upstream = new Trend('upstream_ms', true);
const completed = new Counter('completed_ok');
const httpErrors = new Counter('http_errors');
const clientTimeouts = new Counter('client_timeouts');
const invalidBody = new Counter('invalid_body');

function scenario(startTime, duration) {
  return {
    executor: 'constant-arrival-rate',
    rate: RATE,
    timeUnit: '1s',
    duration,
    startTime,
    preAllocatedVUs: Math.min(MAX_VUS, RATE * 3),
    maxVUs: MAX_VUS,
    gracefulStop: '15s',
  };
}

export const options = {
  discardResponseBodies: false,
  scenarios: {
    warmup: scenario('0s', WARMUP),
    measure: scenario(WARMUP, DURATION),
  },
  // Limiares sempre verdadeiros: só servem para o resumo trazer as métricas do cenário
  // "measure" separadas do aquecimento · always-true thresholds: they only make the summary
  // include the "measure" scenario's metrics apart from the warmup
  thresholds: {
    'iterations{scenario:measure}': ['count>=0'],
    'dropped_iterations{scenario:measure}': ['count>=0'],
    'http_req_duration{scenario:measure}': ['max>=0'],
    'http_reqs{scenario:measure}': ['count>=0'],
  },
  summaryTrendStats: ['avg', 'min', 'med', 'p(90)', 'p(95)', 'p(99)', 'max', 'count'],
};

export default function () {
  // A mesma sequência de ids em todas as execuções · same id sequence in every run
  const id = (exec.scenario.iterationInTest % PRODUCTS) + FIRST_ID;
  const res = http.post(`${BASE_URL}/api/v1/products/${id}/summary/`, null, {
    timeout: '15s',
    tags: { name: 'summary' },
  });
  if (exec.scenario.name !== 'measure') return;

  if (res.status === 0) {
    clientTimeouts.add(1);
    return;
  }
  if (res.status !== 200) {
    httpErrors.add(1, { status: String(res.status) });
    return;
  }
  let body;
  try {
    body = res.json();
  } catch (e) {
    invalidBody.add(1);
    return;
  }
  if (typeof body.summary !== 'string' || body.summary === '' || typeof body.upstream_ms !== 'number') {
    invalidBody.add(1);
    return;
  }
  completed.add(1);
  upstream.add(body.upstream_ms);
  addedLatency.add(res.timings.duration - body.upstream_ms);
}

export function handleSummary(data) {
  const label = __ENV.LABEL || 'summary';
  const out = __ENV.OUT || `${__ENV.RESULTS_DIR || 'results'}/${label}.json`;
  const meta = {
    label,
    base_url: BASE_URL,
    rate: RATE,
    warmup: WARMUP,
    duration: DURATION,
    products: PRODUCTS,
    first_id: FIRST_ID,
    max_vus: MAX_VUS,
  };
  return {
    [out]: JSON.stringify({ meta, metrics: data.metrics }, null, 2),
    stdout: `run ${meta.label} rate=${RATE}/s -> ${out}\n`,
  };
}
