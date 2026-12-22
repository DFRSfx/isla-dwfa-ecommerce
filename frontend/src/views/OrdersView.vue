<script setup lang="ts">
import { computed, onUnmounted, ref } from 'vue'
import { RouterLink, useRoute, useRouter, type LocationQueryRaw } from 'vue-router'
import { get, post, ApiError } from '@/api/client'
import { useFetch } from '@/composables/useFetch'
import { formatDate, formatPrice, fromCents, toCents } from '@/utils/format'
import { buildTrackingSteps } from '@/utils/orderTracking'
import OrderStatusBadge from '@/components/OrderStatusBadge.vue'
import OrderTracking from '@/components/OrderTracking.vue'
import type { Order, OrderPage, OrderStatus, TaskAccepted, TaskStatus } from '@/types'

const PAGE_SIZE = 20

const STATUS_LABELS: Record<OrderStatus, string> = {
  pending: 'Pendente',
  paid: 'Paga',
  shipped: 'Expedida',
  cancelled: 'Cancelada',
}

/** Filter tabs; each maps to the API's ?status= filter. */
const FILTERS: readonly { value: OrderStatus | ''; label: string }[] = [
  { value: '', label: 'Todas' },
  { value: 'pending', label: 'Pendentes' },
  { value: 'paid', label: 'Pagas' },
  { value: 'shipped', label: 'Expedidas' },
  { value: 'cancelled', label: 'Canceladas' },
]

const route = useRoute()
const router = useRouter()

/* ---------- URL-driven filter + page (shareable, survives reload) ---------- */
const statusFilter = computed<OrderStatus | ''>(() => {
  const v = route.query.status
  return typeof v === 'string' && v in STATUS_LABELS ? (v as OrderStatus) : ''
})
const page = computed(() => {
  const n = Number(route.query.page)
  return Number.isInteger(n) && n > 1 ? n : 1
})
const activeFilterLabel = computed(
  () => FILTERS.find((f) => f.value === statusFilter.value)?.label.toLowerCase() ?? '',
)

function setQuery(patch: LocationQueryRaw): void {
  const next: LocationQueryRaw = { ...route.query, ...patch }
  for (const key of Object.keys(next)) {
    if (next[key] === undefined || next[key] === '') delete next[key]
  }
  void router.replace({ query: next })
}

function setFilter(value: OrderStatus | ''): void {
  setQuery({ status: value || undefined, page: undefined })
}

function goTo(p: number): void {
  setQuery({ page: p > 1 ? String(p) : undefined })
  window.scrollTo({ top: 0, behavior: 'smooth' })
}

/* ---------- Data: everything comes from GET /api/v1/orders/ ---------- */
const { data, status, error, reload } = useFetch<OrderPage>(() =>
  get('/api/v1/orders/', {
    status: statusFilter.value || undefined,
    page: page.value > 1 ? page.value : undefined,
  }),
)

const totalPages = computed(() =>
  data.value ? Math.max(1, Math.ceil(data.value.count / PAGE_SIZE)) : 1,
)
const refreshing = computed(() => status.value === 'loading' && data.value !== null)

function lineTotal(price: string, qty: number | undefined): string {
  return formatPrice(fromCents(toCents(price) * (qty ?? 1)))
}

/* ---------- Pay ---------- */
const actionMessage = ref<string | null>(null)
const actionError = ref<string | null>(null)
const payingId = ref<number | null>(null)

async function pay(order: Order): Promise<void> {
  if (payingId.value !== null) return
  payingId.value = order.id
  actionMessage.value = null
  actionError.value = null
  try {
    // The server stamps paid_at; reloading shows it and respects the active filter.
    await post(`/api/v1/orders/${order.id}/pay/`)
    actionMessage.value = `Pagamento da encomenda #${order.id} confirmado. Recibo enviado em segundo plano.`
    await reload()
  } catch (e) {
    if (e instanceof ApiError && e.status === 409) {
      actionError.value = e.message || `A encomenda #${order.id} já não se encontra pendente.`
    } else if (e instanceof Error) {
      actionError.value = e.message
    } else {
      actionError.value = 'Falha ao processar pagamento.'
    }
  } finally {
    payingId.value = null
  }
}

/* ---------- Async report export (POST 202 + GET /api/v1/tasks/<id>/) ---------- */
const REPORT_POLL_MS = 400
const reportPhase = ref<'idle' | 'running' | 'done' | 'error'>('idle')
const reportProgress = ref<{ current: number; total: number } | null>(null)
const reportSummary = ref<{
  orders: number
  amount: string
  byStatus: { label: string; count: number }[]
} | null>(null)
const reportError = ref<string | null>(null)
let pollTimer: ReturnType<typeof setTimeout> | null = null
let activeRun = 0

function stopPolling(): void {
  if (pollTimer !== null) {
    clearTimeout(pollTimer)
    pollTimer = null
  }
}

onUnmounted(() => {
  activeRun += 1
  stopPolling()
})

function parseReportResult(result: Record<string, unknown> | null): {
  orders: number
  amount: string
  byStatus: { label: string; count: number }[]
} {
  const orders = typeof result?.orders === 'number' ? result.orders : 0
  const amount = typeof result?.amount === 'string' ? result.amount : '0.00'
  const rawByStatus =
    result?.by_status && typeof result.by_status === 'object'
      ? (result.by_status as Record<string, unknown>)
      : {}
  const byStatus = Object.entries(rawByStatus)
    .filter(([, v]) => typeof v === 'number' && v > 0)
    .map(([key, v]) => ({
      label: key in STATUS_LABELS ? STATUS_LABELS[key as OrderStatus] : key,
      count: v as number,
    }))
  return { orders, amount, byStatus }
}

async function pollTask(taskId: string, runId: number): Promise<void> {
  if (runId !== activeRun) return
  try {
    const task = await get<TaskStatus>(`/api/v1/tasks/${taskId}/`)
    if (runId !== activeRun) return
    if (task.progress) {
      reportProgress.value = task.progress
    }
    if (task.state === 'SUCCESS') {
      reportSummary.value = parseReportResult(task.result)
      reportPhase.value = 'done'
      return
    }
    if (task.state === 'FAILURE' || task.state === 'REVOKED') {
      reportError.value = task.error || 'Falha ao gerar o relatório de encomendas.'
      reportPhase.value = 'error'
      return
    }
    pollTimer = setTimeout(() => {
      void pollTask(taskId, runId)
    }, REPORT_POLL_MS)
  } catch (e) {
    if (runId !== activeRun) return
    reportError.value = e instanceof Error ? e.message : 'Falha ao consultar estado do relatório.'
    reportPhase.value = 'error'
  }
}

async function startReport(): Promise<void> {
  if (reportPhase.value === 'running') return
  stopPolling()
  const runId = ++activeRun
  reportPhase.value = 'running'
  reportProgress.value = null
  reportSummary.value = null
  reportError.value = null
  try {
    const accepted = await post<TaskAccepted>('/api/v1/reports/orders/')
    if (runId !== activeRun) return
    await pollTask(accepted.id, runId)
  } catch (e) {
    if (runId !== activeRun) return
    reportError.value = e instanceof Error ? e.message : 'Não foi possível iniciar a exportação.'
    reportPhase.value = 'error'
  }
}

function downloadReportCsv(): void {
  const summary = reportSummary.value
  if (!summary) return
  const escapeCsv = (value: string | number): string => `"${String(value).replace(/"/g, '""')}"`
  const rows: string[][] = [
    ['Metrica', 'Valor'],
    ['Total de encomendas', String(summary.orders)],
    ['Montante total (EUR)', summary.amount],
    ...summary.byStatus.map((s) => [`Estado: ${s.label}`, String(s.count)]),
  ]
  const csv = `\uFEFF${rows.map((r) => r.map(escapeCsv).join(';')).join('\n')}\n`
  const blob = new Blob([csv], { type: 'text/csv;charset=utf-8;' })
  const url = URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = url
  link.download = `relatorio-encomendas-${new Date().toISOString().slice(0, 10)}.csv`
  document.body.appendChild(link)
  link.click()
  link.remove()
  URL.revokeObjectURL(url)
}

function escapeHtml(value: string): string {
  return value
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
}

function printReceipt(order: Order): void {
  const win = window.open('', '_blank', 'width=760,height=900')
  if (!win) return
  const rows = (order.items ?? [])
    .map(
      (item) =>
        `<tr>
          <td>${escapeHtml(item.product_name ?? 'Artigo')}</td>
          <td style="text-align:right">${item.quantity ?? 1}</td>
          <td style="text-align:right">${escapeHtml(formatPrice(item.unit_price ?? '0'))}</td>
          <td style="text-align:right">${escapeHtml(lineTotal(item.unit_price, item.quantity))}</td>
        </tr>`,
    )
    .join('')
  const couponLine = order.coupon_code
    ? `<p style="color:#475569;margin:8px 0 0">Cupão aplicado: <strong>${escapeHtml(order.coupon_code)}</strong> (−${order.discount_percent ?? 0}%)</p>`
    : ''
  win.document.write(`<!doctype html>
<html lang="pt-PT">
<head>
  <meta charset="utf-8" />
  <title>Recibo — Encomenda #${order.id}</title>
  <style>
    body { font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif; color: #0f172a; max-width: 680px; margin: 40px auto; padding: 0 24px; line-height: 1.5; }
    h1 { font-size: 20px; letter-spacing: 0.08em; margin: 0 0 4px; }
    .meta { color: #64748b; font-size: 13px; margin-bottom: 24px; }
    table { width: 100%; border-collapse: collapse; margin: 20px 0; font-size: 14px; }
    th, td { border-bottom: 1px solid #e2e8f0; padding: 10px 6px; text-align: left; }
    th { font-size: 11px; text-transform: uppercase; letter-spacing: 0.06em; color: #64748b; }
    .total { display: flex; justify-content: space-between; font-size: 18px; font-weight: 700; padding-top: 12px; border-top: 2px solid #0f172a; }
    .foot { margin-top: 32px; font-size: 12px; color: #64748b; }
    @media print { button { display: none; } }
  </style>
</head>
<body>
  <h1>ISLA STUDIO</h1>
  <p class="meta">Recibo de demonstração · Encomenda #${order.id} · ${escapeHtml(formatDate(order.created_at, true))} · Estado: ${escapeHtml(STATUS_LABELS[order.status ?? 'paid'] ?? '')}</p>
  <p><strong>Entrega:</strong><br/>${escapeHtml(order.shipping_address ?? '')}</p>
  <table>
    <thead><tr><th>Artigo</th><th style="text-align:right">Qtd.</th><th style="text-align:right">Preço un.</th><th style="text-align:right">Subtotal</th></tr></thead>
    <tbody>${rows}</tbody>
  </table>
  <div class="total"><span>Total pago</span><span>${escapeHtml(formatPrice(order.total))}</span></div>
  ${couponLine}
  <p class="foot">Documento gerado localmente para demonstração académica (DWFA · ISLA Gaia). Pagamento simulado.</p>
</body>
</html>`)
  win.document.close()
  win.focus()
  win.print()
}

function dismissReport(): void {
  activeRun += 1
  stopPolling()
  reportPhase.value = 'idle'
  reportProgress.value = null
  reportSummary.value = null
  reportError.value = null
}
</script>

<template>
  <div class="orders container">
    <header class="orders__head">
      <div>
        <h1 class="orders__title">As minhas encomendas</h1>
        <p v-if="data" class="orders__count num" aria-live="polite">
          {{ data.count }} {{ data.count === 1 ? 'encomenda' : 'encomendas' }}
        </p>
      </div>
      <button
        v-if="data && data.count > 0"
        type="button"
        class="btn btn--secondary orders__export"
        :disabled="reportPhase === 'running'"
        :aria-busy="reportPhase === 'running'"
        @click="startReport"
      >
        {{ reportPhase === 'running' ? 'A gerar relatório…' : 'Exportar relatório' }}
      </button>
    </header>

    <section
      v-if="reportPhase !== 'idle'"
      class="report-panel"
      aria-label="Relatório de encomendas"
      aria-live="polite"
    >
      <div v-if="reportPhase === 'running'" class="report-panel__row">
        <div>
          <strong class="kicker">Relatório assíncrono em curso</strong>
          <p v-if="reportProgress && reportProgress.total > 0" class="muted num">
            Processadas {{ reportProgress.current }} de {{ reportProgress.total }} encomendas…
          </p>
          <p v-else class="muted">A aguardar resposta do worker…</p>
        </div>
        <progress
          v-if="reportProgress && reportProgress.total > 0"
          class="report-panel__bar"
          :value="reportProgress.current"
          :max="reportProgress.total"
        />
      </div>

      <div v-else-if="reportPhase === 'done' && reportSummary" class="report-panel__row">
        <div>
          <strong class="kicker">Relatório concluído</strong>
          <p class="report-panel__metrics num">
            {{ reportSummary.orders }} {{ reportSummary.orders === 1 ? 'encomenda' : 'encomendas' }}
            · Total: <strong>{{ formatPrice(reportSummary.amount) }}</strong>
            <template v-if="reportSummary.byStatus.length">
              ({{ reportSummary.byStatus.map((s) => `${s.label}: ${s.count}`).join(', ') }})
            </template>
          </p>
        </div>
        <div class="report-panel__actions">
          <button type="button" class="btn btn--secondary" @click="downloadReportCsv">
            Descarregar CSV
          </button>
          <button type="button" class="btn btn--ghost" @click="dismissReport">Fechar</button>
        </div>
      </div>

      <div v-else-if="reportPhase === 'error'" class="report-panel__row" role="alert">
        <div>
          <strong class="kicker">Erro ao gerar relatório</strong>
          <p class="report-panel__error">{{ reportError }}</p>
        </div>
        <div class="report-panel__actions">
          <button type="button" class="btn btn--secondary" @click="startReport">
            Tentar novamente
          </button>
          <button type="button" class="btn btn--ghost" @click="dismissReport">Fechar</button>
        </div>
      </div>
    </section>

    <div class="filters" role="group" aria-label="Filtrar por estado">
      <button
        v-for="f in FILTERS"
        :key="f.value"
        type="button"
        class="filter kicker"
        :aria-pressed="statusFilter === f.value"
        @click="setFilter(f.value)"
      >
        {{ f.label }}
      </button>
    </div>

    <div class="orders__toasts" role="status" aria-live="polite">
      <p v-if="actionMessage" class="banner banner--success">{{ actionMessage }}</p>
    </div>
    <p v-if="actionError" class="banner banner--error orders__error" role="alert">{{ actionError }}</p>

    <div v-if="status === 'loading' && !data" class="list" aria-busy="true">
      <div v-for="n in 2" :key="n" class="card card--sk" aria-hidden="true">
        <div class="skeleton" style="width: 40%; height: 26px" />
        <div class="card__grid">
          <div class="sk-lines">
            <div class="skeleton" style="width: 80%; height: 14px" />
            <div class="skeleton" style="width: 60%; height: 14px" />
            <div class="skeleton" style="width: 30%; height: 20px" />
          </div>
          <div class="sk-lines">
            <div v-for="m in 4" :key="m" class="sk-step">
              <div class="skeleton sk-dot" />
              <div class="skeleton" style="width: 60%; height: 14px" />
            </div>
          </div>
        </div>
      </div>
    </div>

    <div v-else-if="status === 'error' && !data" class="state-block">
      <h3>Não foi possível carregar as encomendas</h3>
      <p>{{ error }}</p>
      <button type="button" class="btn btn--secondary" @click="reload">Tentar novamente</button>
    </div>

    <template v-else-if="data">
      <div v-if="data.results.length === 0 && statusFilter" class="state-block">
        <h3>Sem encomendas {{ activeFilterLabel }}</h3>
        <p>Experimenta outro estado.</p>
        <button type="button" class="btn btn--secondary" @click="setFilter('')">Ver todas</button>
      </div>

      <div v-else-if="data.results.length === 0" class="state-block">
        <h3>Ainda não tens encomendas</h3>
        <p>Quando fizeres a tua primeira encomenda, acompanhas aqui cada etapa.</p>
        <RouterLink :to="{ name: 'products' }" class="btn btn--secondary">Explorar catálogo</RouterLink>
      </div>

      <ul v-else class="list" :class="{ 'is-refreshing': refreshing }">
        <li v-for="order in data.results" :key="order.id">
          <article class="card" :aria-labelledby="`order-${order.id}`">
            <header class="card__head">
              <div>
                <h2 :id="`order-${order.id}`" class="card__title">Encomenda #{{ order.id }}</h2>
                <time class="card__date" :datetime="order.created_at">{{ formatDate(order.created_at, true) }}</time>
              </div>
              <OrderStatusBadge :status="order.status" :labels="STATUS_LABELS" />
            </header>

            <div class="card__grid">
              <div class="card__main">
                <ul v-if="order.items?.length" class="items">
                  <li v-for="item in order.items" :key="item.id" class="items__row">
                    <span>
                      <span class="num muted">{{ item.quantity ?? 1 }} ×</span> {{ item.product_name }}
                    </span>
                    <span class="num">{{ lineTotal(item.unit_price, item.quantity) }}</span>
                  </li>
                </ul>

                <div class="card__total">
                  <span>{{ order.status === 'pending' ? 'Total a pagar' : 'Total pago' }}</span>
                  <strong class="num">{{ formatPrice(order.total) }}</strong>
                </div>
                <p v-if="order.coupon_code" class="card__coupon">
                  Cupão <span class="mono">{{ order.coupon_code }}</span> (−{{ order.discount_percent }}%)
                </p>

                <div class="card__address">
                  <h3 class="kicker">Entrega</h3>
                  <p>{{ order.shipping_address }}</p>
                </div>
              </div>

              <div class="card__tracking">
                <h3 class="kicker">Acompanhamento</h3>
                <OrderTracking
                  :steps="buildTrackingSteps(order)"
                  :failed="order.status === 'cancelled'"
                />
              </div>
            </div>

            <footer v-if="order.status === 'pending'" class="card__foot">
              <button
                type="button"
                class="btn btn--primary"
                :disabled="payingId !== null"
                :aria-busy="payingId === order.id"
                @click="pay(order)"
              >
                {{ payingId === order.id ? 'A processar…' : `Pagar ${formatPrice(order.total)}` }}
              </button>
            </footer>
            <footer
              v-else-if="order.status === 'paid' || order.status === 'shipped'"
              class="card__foot"
            >
              <button
                type="button"
                class="btn btn--secondary"
                @click="printReceipt(order)"
              >
                Recibo (PDF)
              </button>
            </footer>
          </article>
        </li>
      </ul>

      <nav v-if="totalPages > 1" class="pagination" aria-label="Paginação">
        <button
          type="button"
          class="btn btn--ghost"
          :disabled="!data.previous || refreshing"
          @click="goTo(page - 1)"
        >
          <span aria-hidden="true">‹</span> Anteriores
        </button>
        <span class="pagination__label num">Página {{ page }} de {{ totalPages }}</span>
        <button
          type="button"
          class="btn btn--ghost"
          :disabled="!data.next || refreshing"
          @click="goTo(page + 1)"
        >
          Seguintes <span aria-hidden="true">›</span>
        </button>
      </nav>
    </template>
  </div>
</template>

<style scoped>
.orders {
  max-width: var(--w-narrow);
  padding-top: var(--s-8);
}
.orders__head {
  display: flex;
  margin-bottom: var(--s-6);
  align-items: baseline;
  justify-content: space-between;
  gap: var(--s-4);
}
.orders__count {
  font-size: 13px;
  color: var(--c-muted);
}
.filters {
  display: flex;
  gap: var(--s-2);
  margin: 0 -3px var(--s-6);
  padding: 3px;
  overflow-x: auto;
  scrollbar-width: none;
}
.filters::-webkit-scrollbar {
  display: none;
}
.filter {
  flex-shrink: 0;
  height: 36px;
  padding: 0 var(--s-4);
  border: 1px solid var(--c-border-strong);
  border-radius: var(--r-sm);
  background: var(--c-surface);
  color: var(--c-ink);
  font-family: inherit;
  cursor: pointer;
  transition:
    background-color var(--d-base) var(--ease-std),
    border-color var(--d-base) var(--ease-std),
    color var(--d-base) var(--ease-std);
}
.filter:hover {
  border-color: var(--c-ink);
}
.filter[aria-pressed='true'] {
  background: var(--c-ink);
  border-color: var(--c-ink);
  color: var(--c-on-ink);
}
.list.is-refreshing {
  opacity: 0.5;
  pointer-events: none;
  transition: opacity var(--d-base) var(--ease-std);
}
.pagination {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: var(--s-6);
  margin-top: var(--s-10);
}
.pagination__label {
  font-size: 13px;
  color: var(--c-muted);
}
.orders__title {
  font-size: clamp(28px, 4vw, 36px);
  line-height: 1.1;
  letter-spacing: -0.025em;
}
.orders__toasts:not(:empty),
.orders__error {
  margin-bottom: var(--s-6);
}
.list {
  list-style: none;
  display: flex;
  flex-direction: column;
  gap: var(--s-6);
}
.card {
  background: var(--c-surface);
  border: 1px solid var(--c-border);
  border-radius: var(--r-md);
  padding: var(--s-6);
}
.card__head {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: var(--s-4);
  padding-bottom: var(--s-5);
  border-bottom: 1px solid var(--c-border);
}
.card__title {
  font-size: 18px;
  line-height: 26px;
  letter-spacing: -0.01em;
}
.card__date {
  font-size: 13px;
  color: var(--c-muted);
}
.card__grid {
  display: grid;
  grid-template-columns: minmax(0, 1fr) 300px;
  gap: var(--s-10);
  padding-top: var(--s-5);
}
.card__main {
  display: flex;
  flex-direction: column;
  gap: var(--s-4);
}
.items {
  list-style: none;
  display: grid;
  gap: var(--s-2);
  font-size: 14px;
}
.items__row {
  display: flex;
  justify-content: space-between;
  gap: var(--s-4);
}
.muted {
  color: var(--c-muted);
}
.card__total {
  display: flex;
  justify-content: space-between;
  padding-top: var(--s-3);
  border-top: 1px solid var(--c-border);
  font-size: 14px;
}
.card__total strong {
  font-size: 15px;
  font-weight: 600;
}
.card__coupon {
  font-size: 13px;
  color: var(--c-emerald);
}
.card__address .kicker,
.card__tracking .kicker {
  color: var(--c-muted);
  margin-bottom: var(--s-3);
}
.card__address p {
  font-size: 13px;
  line-height: 20px;
  color: var(--c-ink-2);
  white-space: pre-line;
}
.card__foot {
  display: flex;
  justify-content: flex-end;
  margin-top: var(--s-5);
  padding-top: var(--s-5);
  border-top: 1px solid var(--c-border);
}

/* Skeleton */
.card--sk {
  display: flex;
  flex-direction: column;
  gap: var(--s-5);
}
.sk-lines {
  display: flex;
  flex-direction: column;
  gap: var(--s-4);
}
.sk-step {
  display: flex;
  align-items: center;
  gap: var(--s-3);
}
.sk-dot {
  width: 20px;
  height: 20px;
  border-radius: 50%;
}

@media (max-width: 900px) {
  .card__grid {
    grid-template-columns: 1fr;
    gap: var(--s-8);
  }
  .card__foot .btn {
    width: 100%;
  }
}

.orders__export {
  flex-shrink: 0;
}
.report-panel {
  margin-bottom: var(--s-6);
  padding: var(--s-4) var(--s-5);
  border: 1px solid var(--c-border-strong);
  border-radius: var(--r-sm);
  background: var(--c-surface);
}
.report-panel__row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: var(--s-4);
  flex-wrap: wrap;
}
.report-panel__metrics {
  margin-top: var(--s-1);
}
.report-panel__bar {
  width: 180px;
  height: 8px;
  accent-color: var(--c-ink);
}
.report-panel__error {
  margin-top: var(--s-1);
  color: var(--c-danger, #b42318);
}
.report-panel__actions {
  display: flex;
  gap: var(--s-2);
}
</style>
