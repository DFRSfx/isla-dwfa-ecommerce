<script setup lang="ts">
import { computed, ref } from 'vue'
import { RouterLink, useRoute, useRouter, type LocationQueryRaw } from 'vue-router'
import { get, post, ApiError } from '@/api/client'
import { useFetch } from '@/composables/useFetch'
import { formatDate, formatPrice, fromCents, toCents } from '@/utils/format'
import { buildTrackingSteps } from '@/utils/orderTracking'
import OrderStatusBadge from '@/components/OrderStatusBadge.vue'
import OrderTracking from '@/components/OrderTracking.vue'
import type { Paginated, Order, OrderStatus } from '@/types'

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
const { data, status, error, reload } = useFetch<Paginated<Order>>(() =>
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
    actionMessage.value = `Pagamento da encomenda #${order.id} confirmado.`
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
</script>

<template>
  <div class="orders container">
    <header class="orders__head">
      <h1 class="orders__title">As minhas encomendas</h1>
      <p v-if="data" class="orders__count num" aria-live="polite">
        {{ data.count }} {{ data.count === 1 ? 'encomenda' : 'encomendas' }}
      </p>
    </header>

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
              <OrderStatusBadge :status="order.status as OrderStatus" :labels="STATUS_LABELS" />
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
  color: var(--c-positive);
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
</style>
