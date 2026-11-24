// Linha de base: o LLM sozinho, sem Django · baseline: the LLM alone, no Django.
//
// Mesmo prompt e mesmos parâmetros que shop/summary.py, enviado direto ao Ollama. Serve para
// medir o tempo de resposta a carga baixa e a capacidade máxima do LLM, que limitam o que
// qualquer variante do Django pode fazer.
// Same prompt and parameters as shop/summary.py, sent straight to Ollama. Measures the
// response time at low load and the LLM's own capacity, which bound both Django variants.
//
// Variáveis · env vars: LLM_URL (default http://ollama:11434/v1), LLM_MODEL (obrigatório),
// RATE, WARMUP, DURATION, MAX_VUS, LABEL, RESULTS_DIR (como em summary.js)

import http from 'k6/http';
import exec from 'k6/execution';
import { Counter, Trend } from 'k6/metrics';

const LLM_URL = (__ENV.LLM_URL || 'http://ollama:11434/v1').replace(/\/$/, '');
const MODEL = __ENV.LLM_MODEL;
const RATE = parseInt(__ENV.RATE || '2', 10);
const WARMUP = __ENV.WARMUP || '30s';
const DURATION = __ENV.DURATION || '120s';
const MAX_VUS = parseInt(__ENV.MAX_VUS || String(RATE * 15), 10);

const completed = new Counter('completed_ok');
const httpErrors = new Counter('http_errors');
const clientTimeouts = new Counter('client_timeouts');
const tokens = new Trend('completion_tokens');

// Produto fixo e realista; o prompt é o mesmo PROMPT_TEMPLATE da vista
// Fixed realistic product; same PROMPT_TEMPLATE as the view
const PROMPT =
  'Write a one-sentence summary for an online shop of this product.\n' +
  'Name: Wireless Mouse\nCategory: Electronics\nPrice: 24.90 EUR\n' +
  'Description: Ergonomic wireless mouse with silent buttons and a USB receiver.';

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
  scenarios: { warmup: scenario('0s', WARMUP), measure: scenario(WARMUP, DURATION) },
  thresholds: {
    'iterations{scenario:measure}': ['count>=0'],
    'dropped_iterations{scenario:measure}': ['count>=0'],
    'http_req_duration{scenario:measure}': ['max>=0'],
  },
  summaryTrendStats: ['avg', 'min', 'med', 'p(90)', 'p(95)', 'p(99)', 'max', 'count'],
};

export function setup() {
  if (!MODEL) throw new Error('LLM_MODEL em falta · LLM_MODEL missing');
}

export default function () {
  const res = http.post(
    `${LLM_URL}/chat/completions`,
    JSON.stringify({
      model: MODEL,
      messages: [{ role: 'user', content: PROMPT }],
      max_tokens: 60,
      temperature: 0,
      seed: 42,
    }),
    { headers: { 'Content-Type': 'application/json' }, timeout: '15s' },
  );
  if (exec.scenario.name !== 'measure') return;
  if (res.status === 0) return clientTimeouts.add(1);
  if (res.status !== 200) return httpErrors.add(1, { status: String(res.status) });
  completed.add(1);
  try {
    const usage = res.json('usage');
    if (usage && typeof usage.completion_tokens === 'number') tokens.add(usage.completion_tokens);
  } catch (e) {
    // sem usage: não conta tokens · no usage block: tokens not counted
  }
}

export function handleSummary(data) {
  const label = __ENV.LABEL || 'llm';
  const out = `${__ENV.RESULTS_DIR || 'results'}/${label}.json`;
  const meta = { label, base_url: LLM_URL, model: MODEL, rate: RATE, warmup: WARMUP, duration: DURATION, max_vus: MAX_VUS };
  return {
    [out]: JSON.stringify({ meta, metrics: data.metrics }, null, 2),
    stdout: `run ${label} rate=${RATE}/s -> ${out}\n`,
  };
}
