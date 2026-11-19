<script setup lang="ts">
/**
 * Gestão de cupões — ecrã do gestor (M2 · pontos 6 e 9, recurso Coupon).
 *
 * - Rota privada só para o grupo `gestores` (meta.role no router); a API recusa na mesma
 *   a quem não é gestor (IsCouponManagerOrEligibleCustomer → 403).
 * - Lista com pesquisa e página no URL (?search=, ?page=), nos quatro estados.
 * - Criar cupão: os erros 400 da API aparecem ao lado de cada campo.
 * - Ação própria do recurso: ativar / desativar. Código e percentagem de um cupão emitido
 *   não se alteram (a API devolve 400), por isso a interface não oferece essa edição.
 * Tudo pelo cliente tipado (`api`), com os tipos gerados do OpenAPI.
 */
import { computed, reactive, ref, watch } from 'vue'
import { useRoute, useRouter, type LocationQueryRaw } from 'vue-router'
import { api, ApiError } from '@/api/client'
import type { components } from '@/api/schema'
import { useFetch } from '@/composables/useFetch'
import { useFeaturedCoupon } from '@/stores/featuredCoupon'
import { formatDate } from '@/utils/format'
import type { Problem } from '@/types'

const featuredCoupon = useFeaturedCoupon()

type Coupon = components['schemas']['Coupon']
type CouponPage = components['schemas']['PaginatedCouponList']

/* ---------- Estado da lista no URL ---------- */
const route = useRoute()
const router = useRouter()

const search = computed(() => (typeof route.query.search === 'string' ? route.query.search : ''))
const page = computed(() => {
  const n = Number(route.query.page)
  return Number.isInteger(n) && n > 1 ? n : 1
})

function setQuery(patch: LocationQueryRaw): void {
  const next: LocationQueryRaw = { ...route.query, ...patch }
  for (const key of Object.keys(next)) {
    if (next[key] === undefined || next[key] === '') delete next[key]
  }
  void router.replace({ query: next })
}

const searchInput = ref(search.value)
watch(search, (value) => (searchInput.value = value))
function applySearch(): void {
  setQuery({ search: searchInput.value.trim() || undefined, page: undefined })
}

/* ---------- Dados ---------- */
async function loadCoupons(): Promise<CouponPage> {
  const { data, error, response } = await api.GET('/api/v1/coupons/', {
    params: {
      query: { search: search.value || undefined, page: page.value > 1 ? page.value : undefined },
    },
  })
  if (data === undefined) throw new ApiError(response.status, (error ?? null) as Problem | null)
  return data
}

const { data, status, error, reload } = useFetch(loadCoupons)
const coupons = computed<Coupon[]>(() => data.value?.results ?? [])

/**
 * `is_valid` vem da API (Coupon.is_valid() no modelo). Quando é false, as datas e as
 * utilizações da mesma resposta dizem porquê; a decisão continua a ser do servidor.
 */
function stateOf(c: Coupon): { label: string; tone: 'ok' | 'muted' | 'warn' } {
  if (c.is_active === false) return { label: 'Inativo', tone: 'muted' }
  if (c.is_valid) return { label: 'Válido', tone: 'ok' }
  if (new Date(c.valid_from).getTime() > Date.now()) return { label: 'Agendado', tone: 'muted' }
  if (c.max_uses !== undefined && c.times_used >= c.max_uses) return { label: 'Esgotado', tone: 'warn' }
  return { label: 'Expirado', tone: 'warn' }
}

/* ---------- Ativar / desativar e destaque na barra (ações do recurso) ---------- */
const togglingId = ref<number | null>(null)
const featuringId = ref<number | null>(null)
const rowError = ref<string | null>(null)

async function toggleActive(c: Coupon): Promise<void> {
  if (togglingId.value !== null) return
  togglingId.value = c.id
  rowError.value = null
  try {
    const { data: updated, error: problem } = await api.PATCH('/api/v1/coupons/{id}/', {
      params: { path: { id: c.id } },
      body: { is_active: c.is_active === false },
    })
    if (updated && data.value) {
      data.value.results = data.value.results.map((x) => (x.id === updated.id ? updated : x))
      if (c.is_featured && !updated.is_featured) {
        featuredCoupon.set(null)
      }
    } else {
      rowError.value = (problem as Problem | undefined)?.detail ?? `Não foi possível alterar ${c.code}.`
    }
  } catch {
    rowError.value = 'Sem ligação ao servidor.'
  } finally {
    togglingId.value = null
  }
}

async function toggleFeatured(c: Coupon): Promise<void> {
  if (featuringId.value !== null) return
  featuringId.value = c.id
  rowError.value = null
  const next = !c.is_featured
  try {
    const { data: updated, error: problem } = await api.PATCH('/api/v1/coupons/{id}/', {
      params: { path: { id: c.id } },
      body: { is_featured: next },
    })
    if (updated && data.value) {
      data.value.results = data.value.results.map((x) => {
        if (x.id === updated.id) return updated
        return next ? { ...x, is_featured: false } : x
      })
      featuredCoupon.set(
        updated.is_featured
          ? { code: updated.code, discount_percent: updated.discount_percent }
          : null,
      )
    } else {
      const body = problem as Problem | undefined
      rowError.value =
        firstMessage(body?.is_featured) ??
        body?.detail ??
        `Não foi possível alterar o destaque de ${c.code}.`
    }
  } catch {
    rowError.value = 'Sem ligação ao servidor.'
  } finally {
    featuringId.value = null
  }
}

/* ---------- Criar cupão ---------- */
type FieldKey = 'code' | 'discount_percent' | 'valid_from' | 'valid_to' | 'max_uses'
const FIELDS: FieldKey[] = ['code', 'discount_percent', 'valid_from', 'valid_to', 'max_uses']

const emptyForm = (): Record<FieldKey, string> => ({
  code: '',
  discount_percent: '',
  valid_from: '',
  valid_to: '',
  max_uses: '100',
})
const form = reactive(emptyForm())
const fieldErrors = reactive<Partial<Record<FieldKey, string>>>({})
const formError = ref<string | null>(null)
const notice = ref<string | null>(null)
const saving = ref(false)

/** <input type="datetime-local"> dá hora local sem fuso; a API quer ISO 8601. */
function toIso(local: string): string {
  return local ? new Date(local).toISOString() : ''
}

function firstMessage(value: unknown): string | null {
  if (Array.isArray(value) && value.length) return String(value[0])
  return typeof value === 'string' && value ? value : null
}

async function createCoupon(): Promise<void> {
  if (saving.value) return
  saving.value = true
  formError.value = null
  notice.value = null
  for (const key of FIELDS) delete fieldErrors[key]

  try {
    const { data: created, error: problem, response } = await api.POST('/api/v1/coupons/', {
      body: {
        code: form.code,
        discount_percent: Number(form.discount_percent),
        valid_from: toIso(form.valid_from),
        valid_to: toIso(form.valid_to),
        max_uses: Number(form.max_uses),
      },
    })
    if (created) {
      notice.value = `Cupão ${created.code} criado.`
      Object.assign(form, emptyForm())
      await reload()
      return
    }
    const body = (problem ?? null) as Problem | null
    let anyField = false
    for (const key of FIELDS) {
      const message = firstMessage(body?.[key])
      if (message) {
        fieldErrors[key] = message
        anyField = true
      }
    }
    if (!anyField) formError.value = body?.detail ?? `Erro ${response.status} ao criar o cupão.`
  } catch {
    formError.value = 'Sem ligação ao servidor.'
  } finally {
    saving.value = false
  }
}
</script>

<template>
  <div class="gestao container">
    <header class="gestao__head">
      <p class="micro">Gestão</p>
      <h1>Cupões de desconto</h1>
      <p class="muted">Só gestores. Um cupão emitido mantém o código e a percentagem; pode ser desativado.</p>
    </header>

    <div class="gestao__grid">
      <!-- ---------- Lista ---------- -->
      <section aria-labelledby="cp-list-title">
        <h2 id="cp-list-title" class="section__title">Cupões</h2>

        <form class="search" role="search" @submit.prevent="applySearch">
          <label for="cp-search" class="sr-only">Pesquisar por código</label>
          <input id="cp-search" v-model="searchInput" class="input" type="search" placeholder="Pesquisar código" />
          <button type="submit" class="btn btn--secondary">Pesquisar</button>
        </form>

        <p v-if="rowError" class="field__error" role="alert">{{ rowError }}</p>

        <div v-if="status === 'loading' && !data" class="state-block" aria-busy="true">
          <p>A carregar cupões…</p>
        </div>

        <div v-else-if="status === 'error'" class="state-block" role="alert">
          <h3>Não foi possível carregar os cupões</h3>
          <p>{{ error }}</p>
          <button type="button" class="btn btn--secondary" @click="reload">Tentar novamente</button>
        </div>

        <div v-else-if="coupons.length === 0" class="state-block">
          <h3 v-if="search">Nenhum cupão com "{{ search }}"</h3>
          <h3 v-else>Ainda não há cupões</h3>
          <p>Cria o primeiro no formulário ao lado.</p>
        </div>

        <template v-else>
          <table class="table">
            <thead>
              <tr>
                <th scope="col">Código</th>
                <th scope="col">Desconto</th>
                <th scope="col">Validade</th>
                <th scope="col">Utilizações</th>
                <th scope="col">Estado</th>
                <th scope="col"><span class="sr-only">Ações</span></th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="c in coupons" :key="c.id">
                <td class="mono">{{ c.code }}</td>
                <td class="num">{{ c.discount_percent }}%</td>
                <td>{{ formatDate(c.valid_from) }} – {{ formatDate(c.valid_to) }}</td>
                <td class="num">{{ c.times_used }} / {{ c.max_uses }}</td>
                <td><span class="pill" :class="`pill--${stateOf(c).tone}`">{{ stateOf(c).label }}</span></td>
                <td class="row-actions">
                  <button
                    type="button"
                    class="btn btn--sm"
                    :class="c.is_featured ? 'btn--primary' : 'btn--secondary'"
                    :aria-pressed="c.is_featured ? 'true' : 'false'"
                    :disabled="featuringId === c.id || (!c.is_featured && !c.is_valid)"
                    :title="c.is_featured ? 'Remover da barra de anúncio' : 'Mostrar na barra de anúncio da loja'"
                    @click="toggleFeatured(c)"
                  >
                    {{ c.is_featured ? 'Em destaque' : 'Destacar' }}
                  </button>
                  <button
                    type="button"
                    class="btn btn--secondary btn--sm"
                    :disabled="togglingId === c.id"
                    @click="toggleActive(c)"
                  >
                    {{ c.is_active === false ? 'Ativar' : 'Desativar' }}
                  </button>
                </td>
              </tr>
            </tbody>
          </table>

          <nav v-if="data && (data.previous || data.next)" class="pager" aria-label="Páginas">
            <button type="button" class="btn btn--secondary" :disabled="!data.previous" @click="setQuery({ page: page - 1 })">
              Anterior
            </button>
            <span class="num">Página {{ page }}</span>
            <button type="button" class="btn btn--secondary" :disabled="!data.next" @click="setQuery({ page: page + 1 })">
              Seguinte
            </button>
          </nav>
        </template>
      </section>

      <!-- ---------- Criar ---------- -->
      <section aria-labelledby="cp-form-title">
        <h2 id="cp-form-title" class="section__title">Novo cupão</h2>
        <form class="form" novalidate @submit.prevent="createCoupon">
          <div class="field">
            <label for="cp-code">Código</label>
            <input
              id="cp-code"
              v-model="form.code"
              class="input mono"
              autocomplete="off"
              :aria-invalid="fieldErrors.code ? 'true' : 'false'"
              :aria-describedby="fieldErrors.code ? 'cp-code-err' : undefined"
            />
            <span v-if="fieldErrors.code" id="cp-code-err" class="field__error">{{ fieldErrors.code }}</span>
          </div>

          <div class="field">
            <label for="cp-discount">Desconto (%)</label>
            <input
              id="cp-discount"
              v-model="form.discount_percent"
              class="input num"
              type="number"
              inputmode="numeric"
              :aria-invalid="fieldErrors.discount_percent ? 'true' : 'false'"
              :aria-describedby="fieldErrors.discount_percent ? 'cp-discount-err' : undefined"
            />
            <span v-if="fieldErrors.discount_percent" id="cp-discount-err" class="field__error">
              {{ fieldErrors.discount_percent }}
            </span>
          </div>

          <div class="field">
            <label for="cp-from">Válido a partir de</label>
            <input
              id="cp-from"
              v-model="form.valid_from"
              class="input"
              type="datetime-local"
              :aria-invalid="fieldErrors.valid_from ? 'true' : 'false'"
              :aria-describedby="fieldErrors.valid_from ? 'cp-from-err' : undefined"
            />
            <span v-if="fieldErrors.valid_from" id="cp-from-err" class="field__error">{{ fieldErrors.valid_from }}</span>
          </div>

          <div class="field">
            <label for="cp-to">Válido até</label>
            <input
              id="cp-to"
              v-model="form.valid_to"
              class="input"
              type="datetime-local"
              :aria-invalid="fieldErrors.valid_to ? 'true' : 'false'"
              :aria-describedby="fieldErrors.valid_to ? 'cp-to-err' : undefined"
            />
            <span v-if="fieldErrors.valid_to" id="cp-to-err" class="field__error">{{ fieldErrors.valid_to }}</span>
          </div>

          <div class="field">
            <label for="cp-max">Máximo de utilizações</label>
            <input
              id="cp-max"
              v-model="form.max_uses"
              class="input num"
              type="number"
              inputmode="numeric"
              :aria-invalid="fieldErrors.max_uses ? 'true' : 'false'"
              :aria-describedby="fieldErrors.max_uses ? 'cp-max-err' : undefined"
            />
            <span v-if="fieldErrors.max_uses" id="cp-max-err" class="field__error">{{ fieldErrors.max_uses }}</span>
          </div>

          <p v-if="formError" class="field__error" role="alert">{{ formError }}</p>
          <p v-if="notice" class="notice" role="status">{{ notice }}</p>

          <button type="submit" class="btn btn--primary" :disabled="saving">
            {{ saving ? 'A criar…' : 'Criar cupão' }}
          </button>
        </form>
      </section>
    </div>
  </div>
</template>

<style scoped>
.gestao {
  padding-block: var(--s-8, 48px);
}
.gestao__head {
  margin-bottom: var(--s-6, 32px);
}
.gestao__head h1 {
  margin: 4px 0 8px;
}
.gestao__grid {
  display: grid;
  gap: var(--s-8, 48px);
  grid-template-columns: minmax(0, 1fr);
}
@media (min-width: 960px) {
  .gestao__grid {
    grid-template-columns: minmax(0, 2fr) minmax(280px, 1fr);
  }
}
.search {
  display: flex;
  gap: 8px;
  margin-block: 12px 16px;
}
.search .input {
  flex: 1;
}
.table {
  width: 100%;
  border-collapse: collapse;
  font-size: 14px;
}
.table th,
.table td {
  padding: 10px 8px;
  text-align: left;
  border-bottom: 1px solid var(--c-border);
  vertical-align: middle;
}
.table th {
  font-weight: 600;
  color: var(--c-muted);
}
.pill {
  display: inline-block;
  padding: 2px 8px;
  border-radius: 999px;
  font-size: 12px;
  font-weight: 600;
}
.pill--ok {
  background: var(--c-emerald-tint, #dcfce7);
  color: var(--c-emerald);
}
.pill--warn {
  background: var(--c-amber-tint, #fef3c7);
  color: var(--c-amber, #b45309);
}
.pill--muted {
  background: var(--c-sunken);
  color: var(--c-muted);
}
.row-actions {
  display: flex;
  gap: 6px;
  flex-wrap: wrap;
}
.btn--sm {
  padding: 4px 10px;
  font-size: 13px;
}
.pager {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-top: 16px;
}
.form {
  display: grid;
  gap: 16px;
}
.field {
  display: grid;
  gap: 6px;
}
.field label {
  font-weight: 600;
  font-size: 14px;
}
.notice {
  color: var(--c-emerald);
}
.state-block {
  padding: 32px 0;
}
@media (max-width: 640px) {
  .table thead {
    display: none;
  }
  .table tr {
    display: grid;
    grid-template-columns: 1fr auto;
    padding-block: 8px;
    border-bottom: 1px solid var(--c-border);
  }
  .table td {
    border: 0;
    padding: 2px 0;
  }
}
</style>
