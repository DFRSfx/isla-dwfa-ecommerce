<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import { RouterLink } from 'vue-router'
import { get } from '@/api/client'
import { useBagActions } from '@/composables/useBagActions'
import { formatPrice } from '@/utils/format'
import { badgeFor, SIZES, stockState, type Size } from '@/utils/product'
import type { Paginated, Product } from '@/types'
import GarmentFigure from '@/components/GarmentFigure.vue'

const props = withDefaults(
  defineProps<{
    /** Products already in the bag; never recommended. */
    excludeIds?: number[]
    /** Categories in the bag; matching products are shown first. */
    preferCategories?: number[]
    limit?: number
  }>(),
  { excludeIds: () => [], preferCategories: () => [], limit: 4 },
)

const bag = useBagActions()

const pool = ref<Product[]>([])
const status = ref<'loading' | 'ok' | 'error'>('loading')
const sizes = reactive<Record<number, Size>>({})

onMounted(async () => {
  try {
    const page = await get<Paginated<Product>>('/api/v1/products/', { in_stock: 'true' })
    pool.value = page.results
    status.value = 'ok'
  } catch {
    status.value = 'error'
  }
})

/** Same categories as the bag first, then the rest; stable within each group. */
const picks = computed(() => {
  const exclude = new Set(props.excludeIds)
  const prefer = new Set(props.preferCategories)
  const candidates = pool.value.filter((p) => !exclude.has(p.id))
  const ranked = [
    ...candidates.filter((p) => prefer.has(p.category)),
    ...candidates.filter((p) => !prefer.has(p.category)),
  ]
  return ranked.slice(0, props.limit)
})

/** 3 business days from today, e.g. "13 de novembro". */
const deliveryDate = computed(() => {
  const d = new Date()
  let added = 0
  while (added < 3) {
    d.setDate(d.getDate() + 1)
    const day = d.getDay()
    if (day !== 0 && day !== 6) added++
  }
  return d.toLocaleDateString('pt-PT', { day: 'numeric', month: 'long' })
})

function sizeOf(id: number): Size {
  return sizes[id] ?? 'M'
}
</script>

<template>
  <section
    v-if="status === 'loading' || picks.length"
    class="cyo"
    aria-labelledby="cyo-title"
    :aria-busy="status === 'loading'"
  >
    <h2 id="cyo-title" class="cyo__title">Completa a tua compra</h2>

    <ul class="cyo__grid">
      <template v-if="status === 'loading'">
        <li v-for="n in limit" :key="n" class="cyo__card" aria-hidden="true">
          <div class="skeleton cyo__sk-media" />
          <div class="skeleton" style="width: 70%; height: 16px" />
          <div class="skeleton" style="width: 40%; height: 14px" />
          <div class="skeleton" style="width: 30%; height: 24px" />
          <div class="skeleton" style="height: 44px" />
        </li>
      </template>

      <li v-for="p in picks" v-else :key="p.id" class="cyo__card">
        <RouterLink :to="{ name: 'product', params: { id: String(p.id) } }" class="cyo__media" tabindex="-1">
          <span class="cyo__figure"><GarmentFigure :seed="p.id" /></span>
          <span
            v-if="badgeFor(p)"
            class="micro cyo__badge"
            :class="`cyo__badge--${badgeFor(p)!.tone}`"
          >
            {{ badgeFor(p)!.label }}
          </span>
        </RouterLink>

        <div class="cyo__info">
          <RouterLink :to="{ name: 'product', params: { id: String(p.id) } }" class="cyo__name">
            {{ p.name }}
          </RouterLink>

          <p class="cyo__stock" :class="{ 'is-low': stockState(p) === 'low' }">
            <svg width="14" height="14" viewBox="0 0 14 14" aria-hidden="true">
              <circle cx="7" cy="7" r="7" fill="currentColor" />
              <path d="M4 7.2l2 2 4-4.4" fill="none" style="stroke: var(--c-on-ink)" stroke-width="1.6" />
            </svg>
            <span>
              {{ stockState(p) === 'low' ? `Últimas ${p.stock} unidades` : 'Em stock' }}
              <span class="cyo__eta">Entrega prevista a {{ deliveryDate }}</span>
            </span>
          </p>

          <p class="cyo__price num">{{ formatPrice(p.price) }}</p>

          <div class="cyo__sizes" role="radiogroup" :aria-label="`Tamanho de ${p.name}`">
            <label v-for="s in SIZES" :key="s" class="cyo__size" :class="{ 'is-selected': sizeOf(p.id) === s }">
              <input
                type="radio"
                class="sr-only"
                :name="`cyo-${p.id}`"
                :value="s"
                :checked="sizeOf(p.id) === s"
                @change="sizes[p.id] = s"
              />
              {{ s }}
            </label>
          </div>

          <button
            type="button"
            class="btn btn--secondary btn--block cyo__add"
            :aria-label="`Adicionar ${p.name}, tamanho ${sizeOf(p.id)}, ao saco`"
            @click="bag.add(p, sizeOf(p.id), 1)"
          >
            Adicionar
            <svg width="16" height="16" viewBox="0 0 20 20" aria-hidden="true">
              <path d="M4 7h12l-1 11H5L4 7zM7 7V5.5a3 3 0 0 1 6 0V7" fill="none" stroke="currentColor" stroke-width="1.5" />
            </svg>
          </button>
        </div>
      </li>
    </ul>
  </section>
</template>

<style scoped>
.cyo {
  margin-top: var(--s-16);
  padding-top: var(--s-10);
  border-top: 1px solid var(--c-border);
}
.cyo__title {
  position: relative;
  padding-left: var(--s-4);
  font-size: 13px;
  line-height: 20px;
  font-weight: 700;
  letter-spacing: 0.14em;
  text-transform: uppercase;
}
/* Accent rule, as in the reference — in ink, not a brand colour. */
.cyo__title::before {
  content: '';
  position: absolute;
  left: 0;
  top: 0;
  bottom: 0;
  width: 3px;
  background: var(--c-ink);
}

.cyo__grid {
  list-style: none;
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: var(--s-6);
  margin-top: var(--s-6);
}
.cyo__card {
  display: flex;
  flex-direction: column;
  gap: var(--s-3);
  padding: var(--s-4);
  background: var(--c-surface);
  border: 1px solid var(--c-border);
  border-radius: var(--r-md);
  transition: border-color var(--d-base) var(--ease-std);
}
.cyo__card:hover {
  border-color: var(--c-border-strong);
}
.cyo__sk-media {
  aspect-ratio: 1;
}

.cyo__media {
  position: relative;
  display: grid;
  place-items: center;
  aspect-ratio: 1;
  overflow: hidden;
  background: var(--c-sunken);
  border-radius: var(--r-sm);
}
.cyo__figure {
  width: 62%;
  transition: transform var(--d-slow) var(--ease-out);
}
.cyo__card:hover .cyo__figure {
  transform: scale(1.04);
}
.cyo__badge {
  position: absolute;
  top: var(--s-2);
  left: var(--s-2);
  padding: var(--s-1) var(--s-2);
  border-radius: var(--r-sm);
}
.cyo__badge--new {
  background: var(--c-ink);
  color: var(--c-on-ink);
}
.cyo__badge--low {
  background: var(--c-caution-tint);
  color: var(--c-caution);
}

.cyo__info {
  flex: 1;
  display: flex;
  flex-direction: column;
  gap: var(--s-2);
}
.cyo__name {
  display: -webkit-box;
  overflow: hidden;
  min-height: 44px;
  color: var(--c-ink);
  font-size: 15px;
  font-weight: 600;
  line-height: 22px;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
}
.cyo__name:hover {
  color: var(--c-ink);
  text-decoration: underline;
  text-underline-offset: 3px;
}
.cyo__stock {
  display: flex;
  gap: var(--s-2);
  font-size: 13px;
  line-height: 18px;
  font-weight: 500;
  color: var(--c-positive);
}
.cyo__stock svg {
  flex-shrink: 0;
  margin-top: 2px;
}
.cyo__stock.is-low {
  color: var(--c-caution);
}
.cyo__eta {
  display: block;
  font-weight: 400;
}
.cyo__price {
  margin-top: var(--s-1);
  font-size: 22px;
  line-height: 28px;
  font-weight: 700;
  letter-spacing: -0.02em;
}
.cyo__sizes {
  display: grid;
  grid-template-columns: repeat(5, minmax(0, 1fr));
  gap: 2px;
  margin-top: auto;
}
.cyo__size {
  display: grid;
  place-items: center;
  height: 32px;
  border: 1px solid var(--c-border);
  border-radius: var(--r-sm);
  font-size: 12px;
  font-weight: 600;
  cursor: pointer;
  transition:
    background-color var(--d-fast) var(--ease-std),
    border-color var(--d-fast) var(--ease-std),
    color var(--d-fast) var(--ease-std);
}
.cyo__size:hover {
  border-color: var(--c-ink);
}
.cyo__size.is-selected {
  background: var(--c-ink);
  border-color: var(--c-ink);
  color: var(--c-on-ink);
}
.cyo__size:has(input:focus-visible) {
  outline: 2px solid var(--c-focus);
  outline-offset: 1px;
}
.cyo__add {
  height: 48px;
  letter-spacing: 0.06em;
  text-transform: uppercase;
  font-size: 13px;
}

@media (max-width: 1100px) {
  .cyo__grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}
@media (max-width: 520px) {
  .cyo__grid {
    grid-template-columns: 1fr;
  }
}
</style>
