<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useRoute, useRouter, type LocationQueryRaw } from 'vue-router'
import { get } from '@/api/client'
import { useFetch } from '@/composables/useFetch'
import { useDebounce } from '@/composables/useDebounce'
import { useBagActions } from '@/composables/useBagActions'
import type { Size } from '@/utils/product'
import type { Product, ProductPage } from '@/types'
import ValueProps from '@/components/ValueProps.vue'
import CategoryChips from '@/components/CategoryChips.vue'
import SortSelect, { type SortOption } from '@/components/SortSelect.vue'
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
const { data, status, error, reload } = useFetch<ProductPage>(() =>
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

/* ---------- Actions ---------- */
function open(id: number): void {
  void router.push({ name: 'product', params: { id: String(id) } })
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
  // Volta ao topo da lista (a 80 px, por baixo do cabeçalho fixo), sem animar se o
  // utilizador pediu menos movimento.
  if (toolbar.value) {
    const top = toolbar.value.getBoundingClientRect().top + window.scrollY - 80
    const reduce = window.matchMedia?.('(prefers-reduced-motion: reduce)').matches
    window.scrollTo({ top, behavior: reduce ? 'auto' : 'smooth' })
  }
}
</script>

<template>
  <div class="catalog">
    <div class="container catalog__props">
      <ValueProps />
    </div>

    <section id="catalogo" ref="toolbar" class="catalog__section" aria-labelledby="catalog-title">
      <div class="toolbar">
        <div class="container">
          <div class="toolbar__head">
            <h1 id="catalog-title" class="catalog__title">Catálogo</h1>
            <p class="catalog__meta num" aria-live="polite">
              <template v-if="data">
                {{ data.count }} {{ data.count === 1 ? 'artigo' : 'artigos' }}
                <span v-if="totalPages > 1"> · Página {{ page }} de {{ totalPages }}</span>
              </template>
            </p>
          </div>

          <CategoryChips
            :model-value="category"
            @update:model-value="setQuery({ category: $event === null ? undefined : String($event) })"
          />

          <div class="toolbar__row">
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
                class="input search__input"
                placeholder="Pesquisar por nome ou SKU"
                autocomplete="off"
              />
            </div>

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

              <button v-if="hasFilters" type="button" class="text-btn" @click="clearFilters">
                Limpar filtros
              </button>
            </div>
          </div>
        </div>
      </div>

      <div class="container catalog__results" :aria-busy="status === 'loading'">
        <div v-if="showSkeleton" class="grid">
          <ProductCardSkeleton v-for="n in 8" :key="n" />
        </div>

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

          <div v-else class="grid" :class="{ 'is-refreshing': isRefreshing }">
            <ProductCard
              v-for="p in data.results"
              :key="p.id"
              :product="p"
              @select="open"
              @quick-add="quickAdd"
            />
          </div>

          <nav v-if="totalPages > 1" class="pagination" aria-label="Paginação">
            <button
              type="button"
              class="btn btn--ghost"
              :disabled="!data.previous || isRefreshing"
              @click="goTo(page - 1)"
            >
              <span aria-hidden="true">‹</span> Anterior
            </button>
            <span class="pagination__label num">Página {{ page }} de {{ totalPages }}</span>
            <button
              type="button"
              class="btn btn--ghost"
              :disabled="!data.next || isRefreshing"
              @click="goTo(page + 1)"
            >
              Seguinte <span aria-hidden="true">›</span>
            </button>
          </nav>
        </template>
      </div>
    </section>
  </div>
</template>

<style scoped>
.catalog__props {
  margin-top: var(--s-6);
}

.catalog__section {
  margin-top: var(--s-10);
}


.toolbar {
  position: sticky;
  top: var(--header-h);
  z-index: 10;
  padding: var(--s-4) 0;
  background: var(--c-canvas);
  border-bottom: 1px solid var(--c-border);
}
.toolbar__head {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: var(--s-4);
  margin-bottom: var(--s-4);
}
.catalog__title {
  font-size: 24px;
  line-height: 30px;
  letter-spacing: -0.02em;
}
.catalog__meta {
  font-size: 13px;
  color: var(--c-muted);
}
.toolbar__row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: var(--s-4);
  margin-top: var(--s-4);
  flex-wrap: wrap;
}
.search {
  position: relative;
  flex: 1 1 240px;
  max-width: 320px;
}
.search__icon {
  position: absolute;
  left: var(--s-3);
  top: 50%;
  transform: translateY(-50%);
  color: var(--c-muted);
  pointer-events: none;
}
.search__input {
  padding-left: 36px;
}
.toolbar__controls {
  display: flex;
  align-items: center;
  gap: var(--s-5);
  flex-wrap: wrap;
}

/* Switch */
.switch {
  display: inline-flex;
  align-items: center;
  gap: var(--s-2);
  min-height: 44px;
  cursor: pointer;
  font-size: 14px;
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
  width: 32px;
  height: 18px;
  border-radius: 9px;
  background: var(--c-border-strong);
  transition: background-color var(--d-base) var(--ease-std);
}
.switch__thumb {
  position: absolute;
  top: 2px;
  left: 2px;
  width: 14px;
  height: 14px;
  border-radius: 50%;
  background: var(--c-surface);
  transition: transform var(--d-base) var(--ease-std);
}
.switch__input:checked + .switch__track {
  background: var(--c-ink);
}
.switch__input:checked + .switch__track .switch__thumb {
  transform: translateX(14px);
}
.switch__input:focus-visible + .switch__track {
  outline: 2px solid var(--c-cobalt);
  outline-offset: 2px;
}

/* Results */
.catalog__results {
  padding-top: var(--s-8);
}
.catalog__banner {
  display: flex;
  justify-content: space-between;
  margin-bottom: var(--s-6);
}
.grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(260px, 1fr));
  gap: var(--s-10) var(--s-6);
  transition: opacity var(--d-base) var(--ease-std);
}
.grid.is-refreshing {
  opacity: 0.5;
  pointer-events: none;
}
.pagination {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: var(--s-6);
  margin-top: var(--s-16);
}
.pagination__label {
  font-size: 13px;
  color: var(--c-muted);
}

@media (max-width: 900px) {
  .toolbar {
    position: static;
  }
}
@media (max-width: 640px) {
  .grid {
    grid-template-columns: 1fr 1fr;
    gap: var(--s-8) var(--s-3);
  }
  .search {
    max-width: none;
    flex-basis: 100%;
  }
  .toolbar__controls {
    width: 100%;
    justify-content: space-between;
  }
}
</style>
