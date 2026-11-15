<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter, type LocationQueryRaw } from 'vue-router'
import { get } from '@/api/client'
import { useFetch } from '@/composables/useFetch'
import { useDebounce } from '@/composables/useDebounce'
import { useBagActions } from '@/composables/useBagActions'
import { scrollToTarget } from '@/utils/motion'
import { rememberProduct, requestMorph } from '@/utils/pageMorph'
import { EDITORIAL } from '@/content/editorial'
import { vReveal } from '@/directives/motion'
import type { Size } from '@/utils/product'
import type { Paginated, Product } from '@/types'
import ClothingRailHero from '@/components/ClothingRailHero.vue'
import ValueProps from '@/components/ValueProps.vue'
import CategoryChips from '@/components/CategoryChips.vue'
import SortSelect, { type SortOption } from '@/components/SortSelect.vue'
import CatalogTile from '@/components/CatalogTile.vue'
import ProductCard from '@/components/ProductCard.vue'
import ProductCardSkeleton from '@/components/ProductCardSkeleton.vue'

const PAGE_SIZE = 20

const route = useRoute()
const router = useRouter()
const bag = useBagActions()

const toolbar = ref<HTMLElement | null>(null)

/* ---------- URL is the single source of truth ---------- */
function queryString(key: string): string {
  const v = route.query[key]
  return typeof v === 'string' ? v : ''
}

const search = computed(() => queryString('search'))
const category = computed<number | null>(() => {
  const n = Number(queryString('category'))
  return Number.isInteger(n) && n > 0 ? n : null
})
const ordering = computed<SortOption>(() => {
  const v = queryString('ordering')
  return v === 'price' || v === '-price' ? v : ''
})
const inStock = computed(() => queryString('in_stock') === 'true')
const page = computed(() => {
  const n = Number(queryString('page'))
  return Number.isInteger(n) && n > 1 ? n : 1
})

const hasFilters = computed(
  () => !!search.value || category.value !== null || !!ordering.value || inStock.value,
)

function setQuery(patch: LocationQueryRaw, resetPage = true): void {
  const next: LocationQueryRaw = { ...route.query, ...patch }
  if (resetPage) delete next.page
  for (const key of Object.keys(next)) {
    if (next[key] === undefined || next[key] === null || next[key] === '') delete next[key]
  }
  void router.replace({ query: next, hash: route.hash })
}

/* ---------- Search with 300ms debounce ---------- */
const searchInput = ref(search.value)
const debouncedSearch = useDebounce(searchInput, 300)

watch(debouncedSearch, (value) => {
  const trimmed = value.trim()
  if (trimmed !== search.value) setQuery({ search: trimmed || undefined })
})
watch(search, (value) => {
  if (value !== searchInput.value.trim()) searchInput.value = value
})

/* ---------- Data ---------- */
const { data, status, error, reload } = useFetch<Paginated<Product>>(() =>
  get('/api/v1/products/', {
    search: search.value || undefined,
    category: category.value ?? undefined,
    ordering: ordering.value || undefined,
    in_stock: inStock.value ? 'true' : undefined,
    page: page.value > 1 ? page.value : undefined,
  }),
)

const totalPages = computed(() => (data.value ? Math.max(1, Math.ceil(data.value.count / PAGE_SIZE)) : 1))
const isRefreshing = computed(() => status.value === 'loading' && data.value !== null)
const showSkeleton = computed(() => status.value === 'loading' && data.value === null)

/* ---------- Capa: peças em stock, independentes dos filtros do catálogo ---------- */
const { data: railData, status: railStatus } = useFetch<Paginated<Product>>(() =>
  get('/api/v1/products/', { in_stock: 'true' }),
)
const railProducts = computed(() => railData.value?.results ?? [])
const railLoading = computed(() => railStatus.value === 'loading' && railData.value === null)

/* ---------- Grelha: revista sem filtros, ferramenta com filtros ---------- */
const FEATURE_INDEXES = [0, 9] as const
const INTERLUDE_AFTER = 8
const MIN_EDITORIAL = 6

type Tile =
  | { kind: 'product'; key: string; product: Product; feature: boolean; side: 'start' | 'end'; delay: number }
  | { kind: 'interlude'; key: string }

/** Layout editorial só na primeira página sem filtros; pesquisa e filtros pedem uma grelha regular. */
const editorial = computed(
  () => !hasFilters.value && page.value === 1 && (data.value?.results.length ?? 0) >= MIN_EDITORIAL,
)

const tiles = computed<Tile[]>(() => {
  const results = data.value?.results ?? []
  const list: Tile[] = []
  results.forEach((product, index) => {
    const featureAt = editorial.value ? FEATURE_INDEXES.indexOf(index as (typeof FEATURE_INDEXES)[number]) : -1
    list.push({
      kind: 'product',
      key: `p-${product.id}`,
      product,
      feature: featureAt >= 0,
      side: featureAt === 1 ? 'end' : 'start',
      delay: (index % 4) * 0.06,
    })
    if (editorial.value && index === INTERLUDE_AFTER && results.length > INTERLUDE_AFTER + 1) {
      list.push({ kind: 'interlude', key: 'interlude' })
    }
  })
  return list
})

/* ---------- Actions ---------- */
function open(id: number): void {
  const product = data.value?.results.find((p) => p.id === id)
  // O card transforma-se na galeria do detalhe (só para a frente; ver utils/pageMorph).
  if (product) requestMorph(product)
  void router.push({ name: 'product', params: { id: String(id) } })
}

function openFromRail(product: Product): void {
  rememberProduct(product)
  void router.push({ name: 'product', params: { id: String(product.id) } })
}

function quickAdd(product: Product, size: Size): void {
  bag.add(product, size, 1)
}

function clearFilters(): void {
  searchInput.value = ''
  void router.replace({ query: {}, hash: route.hash })
}

function goTo(p: number): void {
  setQuery({ page: p > 1 ? String(p) : undefined }, false)
  if (toolbar.value) scrollToTarget(toolbar.value, -80)
}

/* Um link direto com filtros (ex.: /products?search=tee) abre já no catálogo, não na capa. */
onMounted(() => {
  if ((hasFilters.value || page.value > 1) && !route.hash) {
    void router.replace({ query: route.query, hash: '#catalogo' })
  }
})
</script>

<template>
  <div class="catalog">
    <ClothingRailHero :products="railProducts" :loading="railLoading" @select="openFromRail" />

    <section id="catalogo" ref="toolbar" class="catalog__section" aria-labelledby="catalog-title">
      <header class="container catalog__head">
        <h2 id="catalog-title" v-reveal="'lines'" class="catalog__title">Catálogo</h2>
        <div class="catalog__aside">
          <div class="search">
            <svg class="search__icon" width="16" height="16" viewBox="0 0 16 16" aria-hidden="true">
              <circle cx="7" cy="7" r="5" fill="none" stroke="currentColor" stroke-width="1.5" />
              <path d="M11 11l3.5 3.5" stroke="currentColor" stroke-width="1.5" />
            </svg>
            <label for="catalog-search" class="sr-only">Pesquisar produtos</label>
            <input
              id="catalog-search"
              v-model="searchInput"
              type="search"
              class="search__input"
              placeholder="Pesquisar por nome ou SKU"
              autocomplete="off"
            />
          </div>
          <p class="catalog__meta num" aria-live="polite">
            <template v-if="data">
              {{ data.count }} {{ data.count === 1 ? 'artigo' : 'artigos' }}
              <span v-if="totalPages > 1"> · Página {{ page }} de {{ totalPages }}</span>
            </template>
          </p>
        </div>
      </header>

      <div class="toolbar">
        <div class="container toolbar__inner">
          <CategoryChips
            class="toolbar__chips"
            :model-value="category"
            @update:model-value="setQuery({ category: $event === null ? undefined : String($event) })"
          />

          <div class="toolbar__controls">
            <label class="switch">
              <input
                type="checkbox"
                role="switch"
                class="switch__input"
                :checked="inStock"
                @change="setQuery({ in_stock: ($event.target as HTMLInputElement).checked ? 'true' : undefined })"
              />
              <span class="switch__track" aria-hidden="true"><span class="switch__thumb" /></span>
              <span class="switch__label">Apenas em stock</span>
            </label>

            <SortSelect
              :model-value="ordering"
              @update:model-value="setQuery({ ordering: $event || undefined })"
            />

            <button v-if="hasFilters" type="button" class="text-btn toolbar__clear" @click="clearFilters">
              Limpar filtros
            </button>
          </div>
        </div>
      </div>

      <div class="container catalog__results" :aria-busy="status === 'loading'">
        <ul v-if="showSkeleton" class="grid" aria-hidden="true">
          <li v-for="n in 8" :key="n" class="tile"><ProductCardSkeleton /></li>
        </ul>

        <div v-else-if="status === 'error' && !data" class="state-block">
          <h3>Não foi possível carregar o catálogo</h3>
          <p>{{ error }}</p>
          <button type="button" class="btn btn--secondary" @click="reload">Tentar novamente</button>
        </div>

        <template v-else-if="data">
          <div v-if="status === 'error'" class="banner banner--error catalog__banner" role="alert">
            {{ error }}
            <button type="button" class="text-btn" @click="reload">Tentar novamente</button>
          </div>

          <div v-if="data.results.length === 0" class="state-block">
            <h3>Nada encontrado</h3>
            <p>Tenta outro termo ou remove filtros.</p>
            <button v-if="hasFilters" type="button" class="btn btn--secondary" @click="clearFilters">
              Limpar filtros
            </button>
          </div>

          <ul v-else class="grid" :class="{ 'is-refreshing': isRefreshing, 'grid--editorial': editorial }">
            <template v-for="t in tiles" :key="t.key">
              <CatalogTile v-if="t.kind === 'product'" :feature="t.feature" :side="t.side" :delay="t.delay">
                <ProductCard
                  :product="t.product"
                  :class="{ 'is-feature': t.feature }"
                  @select="open"
                  @quick-add="quickAdd"
                />
              </CatalogTile>
              <li v-else class="tile tile--interlude">
                <p v-reveal="'lines'" class="interlude__text">{{ EDITORIAL.interlude }}</p>
                <p class="interlude__note">{{ EDITORIAL.interludeNote }}</p>
              </li>
            </template>
          </ul>

          <nav v-if="totalPages > 1" class="pagination" aria-label="Paginação">
            <button
              type="button"
              class="pagination__btn"
              :disabled="!data.previous || isRefreshing"
              @click="goTo(page - 1)"
            >
              <svg width="14" height="14" viewBox="0 0 14 14" aria-hidden="true">
                <path d="M12.5 7h-11M6 2.5L1.5 7 6 11.5" fill="none" stroke="currentColor" stroke-width="1.4" />
              </svg>
              Anterior
            </button>
            <span class="pagination__label num">Página {{ page }} de {{ totalPages }}</span>
            <button
              type="button"
              class="pagination__btn"
              :disabled="!data.next || isRefreshing"
              @click="goTo(page + 1)"
            >
              Seguinte
              <svg width="14" height="14" viewBox="0 0 14 14" aria-hidden="true">
                <path d="M1.5 7h11M8 2.5L12.5 7 8 11.5" fill="none" stroke="currentColor" stroke-width="1.4" />
              </svg>
            </button>
          </nav>
        </template>
      </div>
    </section>

    <div class="container catalog__props">
      <ValueProps />
    </div>
  </div>
</template>

<style scoped>
.catalog__section {
  margin-top: var(--space-section);
}

/* ---------- Cabeçalho do catálogo ---------- */
.catalog__head {
  display: flex;
  align-items: flex-end;
  justify-content: space-between;
  gap: var(--s-6);
  padding-bottom: var(--s-6);
}
.catalog__title {
  font-family: var(--font-display);
  font-size: var(--t-display);
  font-weight: 400;
  line-height: 0.95;
  letter-spacing: -0.03em;
}
.catalog__aside {
  display: flex;
  flex-direction: column;
  align-items: flex-end;
  gap: var(--s-2);
  flex: 0 1 320px;
  min-width: 0;
  padding-bottom: 0.4em;
}
.catalog__meta {
  min-height: 1.5em;
  font-size: var(--t-small);
  color: var(--c-muted);
  text-align: right;
}
.search {
  position: relative;
  width: 100%;
}
.search__icon {
  position: absolute;
  left: 0;
  top: 50%;
  transform: translateY(-50%);
  color: var(--c-ink);
  pointer-events: none;
}
.search__input {
  width: 100%;
  height: 44px;
  padding: 0 0 0 26px;
  border: none;
  border-bottom: 1px solid var(--c-border-strong);
  border-radius: 0;
  background: transparent;
  color: var(--c-ink);
  caret-color: var(--c-accent);
  font: inherit;
  font-size: var(--t-small);
  transition: border-color var(--d-fast) var(--ease-std);
}
.search__input::placeholder {
  color: var(--c-muted);
  opacity: 1;
}
.search__input:hover {
  border-color: var(--c-ink-2);
}
.search__input:focus {
  outline: none;
  border-color: var(--c-ink);
  box-shadow: 0 1px 0 var(--c-ink);
}

/* ---------- Filtros: uma só linha fixa por baixo do cabeçalho ---------- */
.toolbar {
  position: sticky;
  top: var(--header-h);
  z-index: 10;
  background: var(--c-canvas);
  border-top: 1px solid var(--c-ink);
  border-bottom: 1px solid var(--c-border);
}
.toolbar__inner {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: var(--s-2) var(--s-10);
  padding-block: var(--s-2);
}
.toolbar__chips {
  flex: 1 1 auto;
  min-width: 0;
}
.toolbar__controls {
  display: flex;
  flex: 0 0 auto;
  align-items: center;
  gap: var(--s-2) var(--s-8);
}
.toolbar__clear {
  min-height: 44px;
}

/* Switch */
.switch {
  display: inline-flex;
  align-items: center;
  gap: var(--s-3);
  min-height: 44px;
  cursor: pointer;
  font-size: var(--t-small);
  color: var(--c-ink);
}
.switch__input {
  position: absolute;
  opacity: 0;
  width: 1px;
  height: 1px;
}
.switch__track {
  position: relative;
  width: 36px;
  height: 20px;
  border-radius: var(--r-pill);
  background: var(--c-border-strong);
  transition: background-color var(--d-base) var(--ease-std);
}
.switch__thumb {
  position: absolute;
  top: 3px;
  left: 3px;
  width: 14px;
  height: 14px;
  border-radius: 50%;
  background: var(--c-surface);
  transition: transform var(--d-base) var(--ease-out);
}
.switch__input:checked + .switch__track {
  background: var(--c-ink);
}
.switch__input:checked + .switch__track .switch__thumb {
  transform: translateX(16px);
  background: var(--c-on-ink);
}
.switch__input:focus-visible + .switch__track {
  outline: 2px solid var(--c-focus);
  outline-offset: 3px;
}

/* ---------- Resultados ---------- */
.catalog__results {
  padding-top: var(--s-10);
}
.catalog__banner {
  display: flex;
  justify-content: space-between;
  gap: var(--s-4);
  margin-bottom: var(--s-6);
}

/* Grelha de 12 colunas. `dense` deixa os cards pequenos encostarem aos destaques. */
.grid {
  list-style: none;
  display: grid;
  grid-template-columns: repeat(12, minmax(0, 1fr));
  grid-auto-flow: row dense;
  gap: var(--s-12) var(--s-5);
  transition: opacity var(--d-base) var(--ease-std);
}
.grid.is-refreshing {
  opacity: 0.5;
  pointer-events: none;
}
.tile {
  grid-column: span 3;
  min-width: 0;
}
.tile--feature {
  grid-column: span 6;
  grid-row: span 2;
}
.tile--feature.tile--end {
  grid-column: 7 / span 6;
}

/* Interlúdio editorial: uma frase a toda a largura, a meio do catálogo. */
.tile--interlude {
  grid-column: 1 / -1;
  display: grid;
  grid-template-columns: repeat(12, minmax(0, 1fr));
  column-gap: var(--s-5);
  padding-block: clamp(32px, 6vw, 96px);
}
.interlude__text {
  grid-column: 2 / span 9;
  font-family: var(--font-display);
  font-size: var(--t-display);
  font-style: italic;
  line-height: 1.02;
  letter-spacing: -0.03em;
  text-wrap: balance;
  overflow-wrap: anywhere;
}
.interlude__note {
  grid-column: 2 / span 6;
  margin-top: var(--s-6);
  font-size: var(--t-small);
  color: var(--c-muted);
}

/* ---------- Paginação ---------- */
.pagination {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: var(--s-4);
  margin-top: var(--s-24);
  padding-top: var(--s-4);
  border-top: 1px solid var(--c-ink);
}
.pagination__btn {
  display: inline-flex;
  align-items: center;
  gap: var(--s-3);
  min-height: 48px;
  padding: 0;
  border: none;
  background: none;
  color: var(--c-ink);
  font: inherit;
  font-size: var(--t-label);
  font-weight: 600;
  letter-spacing: 0.14em;
  text-transform: uppercase;
  cursor: pointer;
  transition: color var(--d-fast) var(--ease-std);
}
.pagination__btn:hover:not(:disabled) {
  color: var(--c-accent-ink);
}
.pagination__btn:disabled {
  color: var(--c-muted);
  opacity: 0.6;
  cursor: not-allowed;
}
.pagination__label {
  font-size: var(--t-small);
  color: var(--c-muted);
}

.catalog__props {
  margin-top: var(--space-section);
}

@media (max-width: 1099px) {
  .tile {
    grid-column: span 4;
  }
  .tile--feature {
    grid-column: span 8;
  }
  .tile--feature.tile--end {
    grid-column: 5 / span 8;
  }
  .interlude__text {
    grid-column: 1 / -1;
  }
  .interlude__note {
    grid-column: 1 / -1;
  }
}
@media (max-width: 1099px) {
  .toolbar__inner {
    flex-wrap: wrap;
  }
  .toolbar__chips {
    flex-basis: 100%;
  }
}
@media (max-width: 900px) {
  .toolbar {
    position: static;
  }
}
@media (max-width: 639px) {
  .catalog__head {
    flex-direction: column;
    align-items: stretch;
    gap: var(--s-4);
  }
  .catalog__aside {
    flex-basis: auto;
    align-items: stretch;
    padding-bottom: 0;
  }
  .catalog__meta {
    text-align: left;
  }
  .grid {
    gap: var(--s-8) var(--s-3);
  }
  .tile {
    grid-column: span 6;
  }
  .tile--feature,
  .tile--feature.tile--end {
    grid-column: 1 / -1;
    grid-row: auto;
  }
  .toolbar__controls {
    width: 100%;
    flex-wrap: wrap;
    justify-content: space-between;
  }
}
</style>
