<script setup lang="ts">
import { computed, ref, toRef, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { get } from '@/api/client'
import { useOverlay } from '@/composables/useOverlay'
import { useDebounce } from '@/composables/useDebounce'
import { formatPrice } from '@/utils/format'
import type { Paginated, Product } from '@/types'
import { useCategories } from '@/composables/useCategories'
import ProductImage from '@/components/ProductImage.vue'

const props = defineProps<{ open: boolean }>()
const emit = defineEmits<{ close: [] }>()

const MAX_RESULTS = 6

const route = useRoute()
const router = useRouter()

const panel = ref<HTMLElement | null>(null)
const input = ref<HTMLInputElement | null>(null)

useOverlay(toRef(props, 'open'), {
  onClose: () => emit('close'),
  container: panel,
  initialFocus: input,
})

/* ---------- Query + live results ---------- */
const query = ref('')
const debounced = useDebounce(query, 250)
const results = ref<Product[]>([])
const total = ref(0)
const status = ref<'idle' | 'loading' | 'ok' | 'error'>('idle')
let latest = 0

const term = computed(() => debounced.value.trim())

watch(term, async (q) => {
  const id = ++latest
  if (q.length < 2) {
    results.value = []
    total.value = 0
    status.value = 'idle'
    return
  }
  status.value = 'loading'
  try {
    const page = await get<Paginated<Product>>('/api/v1/products/', { search: q })
    if (id !== latest) return
    results.value = page.results.slice(0, MAX_RESULTS)
    total.value = page.count
    status.value = 'ok'
  } catch {
    if (id !== latest) return
    status.value = 'error'
  }
})

watch(
  () => props.open,
  (open) => {
    if (!open) return
    query.value = typeof route.query.search === 'string' ? route.query.search : ''
    void ensureCategories()
  },
)

/* ---------- Suggestions shown before typing ---------- */
const { categories: allCategories, ensure: ensureCategories } = useCategories()
const categories = computed(() => allCategories.value.slice(0, 6))

/* ---------- Navigation ---------- */
function submit(): void {
  const q = query.value.trim()
  emit('close')
  void router.push({ name: 'products', query: q ? { search: q } : {}, hash: '#catalogo' })
}

function openProduct(id: number): void {
  emit('close')
  void router.push({ name: 'product', params: { id: String(id) } })
}

function openCategory(id: number): void {
  emit('close')
  void router.push({ name: 'products', query: { category: String(id) }, hash: '#catalogo' })
}

/** Arrow keys move between the input and the result list. */
function onKeydown(e: KeyboardEvent): void {
  if (e.key !== 'ArrowDown' && e.key !== 'ArrowUp') return
  const items = Array.from(panel.value?.querySelectorAll<HTMLElement>('[data-search-item]') ?? [])
  if (!items.length) return
  const index = items.indexOf(document.activeElement as HTMLElement)
  e.preventDefault()
  if (e.key === 'ArrowDown') {
    items[Math.min(index + 1, items.length - 1)]?.focus()
  } else if (index <= 0) {
    input.value?.focus()
  } else {
    items[index - 1]?.focus()
  }
}
</script>

<template>
  <Teleport to="body">
    <Transition name="search">
      <div v-if="open" class="search">
        <div class="search__scrim" aria-hidden="true" @click="emit('close')" />
        <div
          ref="panel"
          class="search__panel"
          role="dialog"
          aria-modal="true"
          aria-label="Pesquisar"
          @keydown="onKeydown"
        >
          <div class="container">
            <form class="search__form" role="search" @submit.prevent="submit">
              <svg class="search__icon" width="22" height="22" viewBox="0 0 22 22" aria-hidden="true">
                <circle cx="9.5" cy="9.5" r="7" fill="none" stroke="currentColor" stroke-width="1.5" />
                <path d="M14.5 14.5l5.5 5.5" stroke="currentColor" stroke-width="1.5" />
              </svg>
              <label for="site-search" class="sr-only">Pesquisar produtos</label>
              <input
                id="site-search"
                ref="input"
                v-model="query"
                type="search"
                class="search__input"
                placeholder="O que procuras?"
                autocomplete="off"
                spellcheck="false"
                aria-controls="search-results"
              />
              <button
                v-if="query"
                type="button"
                class="search__clear"
                @click="query = ''; input?.focus()"
              >
                Limpar
              </button>
              <button type="button" class="icon-btn search__close" aria-label="Fechar pesquisa" @click="emit('close')">
                <svg width="16" height="16" viewBox="0 0 16 16" aria-hidden="true">
                  <path d="M3 3l10 10M13 3L3 13" stroke="currentColor" stroke-width="1.5" />
                </svg>
              </button>
            </form>

            <div id="search-results" class="search__body" aria-live="polite" data-lenis-prevent>
              <!-- Before typing: category shortcuts -->
              <div v-if="term.length < 2" class="search__suggest">
                <p class="kicker search__label">Explorar</p>
                <div class="search__chips">
                  <button
                    v-for="c in categories"
                    :key="c.id"
                    type="button"
                    class="search__chip"
                    data-search-item
                    @click="openCategory(c.id)"
                  >
                    {{ c.name }}
                  </button>
                  <button type="button" class="search__chip" data-search-item @click="submit">
                    Ver tudo
                  </button>
                </div>
              </div>

              <div v-else-if="status === 'loading' && !results.length" class="search__grid" aria-busy="true">
                <div v-for="n in 3" :key="n" class="search__sk" aria-hidden="true">
                  <div class="skeleton search__sk-thumb" />
                  <div class="search__sk-lines">
                    <div class="skeleton" style="width: 70%; height: 14px" />
                    <div class="skeleton" style="width: 30%; height: 14px" />
                  </div>
                </div>
              </div>

              <p v-else-if="status === 'error'" class="search__empty">
                Não foi possível pesquisar agora. Tenta novamente.
              </p>

              <p v-else-if="status === 'ok' && !results.length" class="search__empty">
                Sem resultados para <strong>“{{ term }}”</strong>. Experimenta outro nome ou um SKU.
              </p>

              <template v-else-if="results.length">
                <div class="search__head">
                  <p class="kicker search__label">Artigos</p>
                  <button type="button" class="text-btn" data-search-item @click="submit">
                    Ver {{ total === 1 ? 'o resultado' : `os ${total} resultados` }}
                    <svg width="12" height="12" viewBox="0 0 14 14" aria-hidden="true">
                      <path d="M1.5 7h11M8 2.5L12.5 7 8 11.5" fill="none" stroke="currentColor" stroke-width="1.4" />
                    </svg>
                  </button>
                </div>
                <ul class="search__grid" :class="{ 'is-stale': status === 'loading' }">
                  <li v-for="p in results" :key="p.id">
                    <button type="button" class="result" data-search-item @click="openProduct(p.id)">
                      <span class="result__thumb"><ProductImage :product="p" variant="thumb" /></span>
                      <span class="result__info">
                        <span class="result__name">{{ p.name }}</span>
                        <span class="result__meta">
                          <span class="num">{{ formatPrice(p.price) }}</span>
                          <span v-if="(p.stock ?? 0) <= 0" class="result__out">Esgotado</span>
                        </span>
                      </span>
                    </button>
                  </li>
                </ul>
              </template>
            </div>
          </div>
        </div>
      </div>
    </Transition>
  </Teleport>
</template>

<style scoped>
.search {
  position: fixed;
  inset: 0;
  z-index: 55;
}
.search__scrim {
  position: absolute;
  inset: 0;
  background: var(--c-scrim);
}
.search__panel {
  position: relative;
  max-height: 85vh;
  display: flex;
  flex-direction: column;
  background: var(--c-surface);
  border-bottom: 1px solid var(--c-border);
  box-shadow: var(--e-overlay);
}

.search__form {
  display: flex;
  align-items: center;
  gap: var(--s-4);
  height: 96px;
  border-bottom: 1px solid var(--c-ink);
}
.search__icon {
  flex-shrink: 0;
  color: var(--c-ink);
}
.search__input {
  flex: 1;
  min-width: 0;
  height: 100%;
  border: none;
  background: transparent;
  color: var(--c-ink);
  font: inherit;
  font-size: clamp(20px, 3vw, 28px);
  font-weight: 500;
  letter-spacing: -0.02em;
}
.search__input::placeholder {
  color: var(--c-faint);
}
.search__input:focus {
  outline: none;
}
.search__input::-webkit-search-cancel-button {
  display: none;
}
.search__clear {
  border: none;
  background: none;
  padding: var(--s-2);
  font: inherit;
  font-size: 13px;
  color: var(--c-muted);
  cursor: pointer;
}
.search__clear:hover {
  color: var(--c-ink);
}
.search__close {
  margin-right: calc(var(--s-3) * -1);
}

.search__body {
  overflow-y: auto;
  overscroll-behavior: contain;
  padding: var(--s-6) 0 var(--s-8);
}
.search__label {
  color: var(--c-muted);
}
.search__suggest .search__label {
  margin-bottom: var(--s-3);
}
.search__chips {
  display: flex;
  flex-wrap: wrap;
  gap: var(--s-2);
}
.search__chip {
  height: 36px;
  padding: 0 var(--s-4);
  border: 1px solid var(--c-border-strong);
  border-radius: var(--r-sm);
  background: var(--c-surface);
  color: var(--c-ink);
  font: inherit;
  font-size: 13px;
  font-weight: 500;
  cursor: pointer;
  transition: border-color var(--d-fast) var(--ease-std);
}
.search__chip:hover {
  border-color: var(--c-ink);
}
.search__head {
  display: flex;
  justify-content: space-between;
  align-items: baseline;
  margin-bottom: var(--s-4);
}
.search__empty {
  font-size: 14px;
  color: var(--c-muted);
}
.search__empty strong {
  color: var(--c-ink);
  font-weight: 600;
}

.search__grid {
  list-style: none;
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: var(--s-2) var(--s-6);
  transition: opacity var(--d-base) var(--ease-std);
}
.search__grid.is-stale {
  opacity: 0.5;
}
.result {
  display: flex;
  align-items: center;
  gap: var(--s-4);
  width: 100%;
  padding: var(--s-2);
  margin: 0 calc(var(--s-2) * -1);
  border: none;
  border-radius: var(--r-md);
  background: none;
  font: inherit;
  text-align: left;
  color: var(--c-ink);
  cursor: pointer;
  transition: background-color var(--d-fast) var(--ease-std);
}
.result:hover,
.result:focus-visible {
  background: var(--c-sunken);
}
.result__thumb {
  flex-shrink: 0;
  display: grid;
  place-items: center;
  width: 56px;
  height: 70px;
  padding: var(--s-1);
  overflow: hidden;
  background: var(--c-media);
  border-radius: var(--r-sm);
}
.result__thumb:has(.product-image) {
  padding: 0;
}
.result__info {
  display: flex;
  flex-direction: column;
  min-width: 0;
}
.result__name {
  overflow: hidden;
  font-size: 14px;
  font-weight: 500;
  line-height: 20px;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.result__meta {
  display: flex;
  gap: var(--s-2);
  font-size: 13px;
  color: var(--c-muted);
}
.result__out {
  color: var(--c-negative);
}

.search__sk {
  display: flex;
  align-items: center;
  gap: var(--s-4);
  padding: var(--s-2) 0;
}
.search__sk-thumb {
  width: 56px;
  height: 70px;
}
.search__sk-lines {
  flex: 1;
  display: flex;
  flex-direction: column;
  gap: var(--s-2);
}

/* Transitions */
.search-enter-active .search__scrim,
.search-leave-active .search__scrim {
  transition: opacity var(--d-base) var(--ease-std);
}
.search-enter-active .search__panel {
  transition: transform var(--d-slow) var(--ease-out);
}
.search-leave-active .search__panel {
  transition: transform var(--d-exit) var(--ease-in);
}
.search-enter-active,
.search-leave-active {
  transition: opacity var(--d-slow);
}
.search-enter-from .search__scrim,
.search-leave-to .search__scrim {
  opacity: 0;
}
.search-enter-from .search__panel,
.search-leave-to .search__panel {
  transform: translateY(-100%);
}

@media (max-width: 900px) {
  .search__grid {
    grid-template-columns: 1fr 1fr;
  }
}
@media (max-width: 640px) {
  .search__form {
    height: 72px;
    gap: var(--s-3);
  }
  .search__grid {
    grid-template-columns: 1fr;
  }
}
</style>
