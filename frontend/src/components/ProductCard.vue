<script setup lang="ts">
import { computed, ref } from 'vue'
import type { Product } from '@/types'
import { formatPrice } from '@/utils/format'
import { badgeFor, SIZES, stockState, type Size } from '@/utils/product'
import ProductImage from '@/components/ProductImage.vue'

const props = defineProps<{ product: Product }>()
const emit = defineEmits<{
  select: [id: number]
  quickAdd: [product: Product, size: Size]
}>()

const badge = computed(() => badgeFor(props.product))
const soldOut = computed(() => stockState(props.product) === 'out')
const touchOpen = ref(false)
const href = computed(() => `${import.meta.env.BASE_URL}products/${props.product.id}`)

function quickAdd(size: Size): void {
  emit('quickAdd', props.product, size)
  touchOpen.value = false
}
</script>

<template>
  <article
    class="card"
    :class="{ 'is-sold-out': soldOut, 'is-touch-open': touchOpen }"
    @click="emit('select', props.product.id)"
  >
    <div class="card__media">
      <div class="card__figure">
        <ProductImage :product="props.product" variant="thumb" />
      </div>

      <span v-if="badge" class="card__badge micro" :class="`card__badge--${badge.tone}`">
        {{ badge.label }}
      </span>

      <template v-if="!soldOut">
        <button
          type="button"
          class="card__plus"
          :aria-expanded="touchOpen"
          :aria-label="`Adição rápida: ${props.product.name}`"
          @click.stop="touchOpen = !touchOpen"
        >
          <svg width="14" height="14" viewBox="0 0 14 14" aria-hidden="true">
            <path d="M2 7h10M7 2v10" stroke="currentColor" stroke-width="1.5" />
          </svg>
        </button>

        <div class="card__quick" role="group" :aria-label="`Adição rápida ao saco: ${props.product.name}`" @click.stop>
          <span class="card__quick-label kicker">Adição rápida</span>
          <div class="card__sizes">
            <button
              v-for="s in SIZES"
              :key="s"
              type="button"
              class="card__size"
              :aria-label="`Adicionar tamanho ${s} ao saco`"
              @click.stop="quickAdd(s)"
            >
              {{ s }}
            </button>
          </div>
        </div>
      </template>
    </div>

    <div class="card__body">
      <div class="card__meta">
        <span class="kicker card__cat">{{ props.product.category_name }}</span>
        <span v-if="props.product.sku" class="mono card__sku">{{ props.product.sku }}</span>
      </div>
      <h3 class="card__name" :title="props.product.name">
        <!-- Plain anchor (real href for open-in-new-tab); navigation goes through `select`. -->
        <a :href="href" class="card__link" @click.stop.prevent="emit('select', props.product.id)">
          {{ props.product.name }}
        </a>
      </h3>
      <p class="card__price num">{{ formatPrice(props.product.price) }}</p>
    </div>
  </article>
</template>

<style scoped>
.card {
  position: relative;
  display: flex;
  flex-direction: column;
  cursor: pointer;
  transition: transform var(--d-base) var(--ease-std);
}
.card__media {
  position: relative;
  aspect-ratio: 4 / 5;
  overflow: hidden;
  background: var(--c-sunken);
  border: 1px solid transparent;
  border-radius: var(--r-md);
  transition: border-color var(--d-base) var(--ease-std);
}
.card__figure {
  position: absolute;
  inset: 0;
  display: grid;
  place-items: center;
  padding: 0 15%;
  transition: transform var(--d-slow) var(--ease-out);
}
.is-sold-out .card__figure {
  opacity: 0.4;
}

.card__badge {
  position: absolute;
  top: var(--s-3);
  left: var(--s-3);
  padding: var(--s-1) var(--s-2);
  border-radius: var(--r-sm);
}
.card__badge--new {
  background: var(--c-ink);
  color: var(--c-on-ink);
}
.card__badge--low {
  background: var(--c-caution-tint);
  color: var(--c-caution);
}
.card__badge--out {
  background: var(--c-surface);
  color: var(--c-negative);
}

/* Quick add: hover bar on pointer devices, + toggle on touch */
.card__quick {
  position: absolute;
  left: var(--s-2);
  right: var(--s-2);
  bottom: var(--s-2);
  /* Label above, sizes below: the size row always gets the full width,
     so five sizes fit even on narrow two-column mobile cards. */
  display: flex;
  flex-direction: column;
  gap: var(--s-1);
  padding: var(--s-2);
  background: var(--c-surface);
  border-radius: var(--r-md);
  box-shadow: 0 1px 2px rgb(15 23 42 / 0.06);
  transform: translateY(calc(100% + var(--s-2)));
  transition: transform var(--d-base) var(--ease-out);
  cursor: default;
}
.card__quick-label {
  padding: 0 var(--s-1);
  color: var(--c-muted);
  font-size: 10px;
  line-height: 14px;
  letter-spacing: 0.12em;
  text-align: center;
  white-space: nowrap;
}
.card__sizes {
  display: grid;
  grid-template-columns: repeat(5, minmax(0, 1fr));
  gap: 2px;
}
.card__size {
  min-width: 0;
  height: 32px;
  padding: 0;
  border: none;
  border-radius: var(--r-sm);
  background: transparent;
  color: var(--c-ink);
  font: inherit;
  font-size: 12px;
  font-weight: 600;
  cursor: pointer;
  transition:
    background-color var(--d-fast) var(--ease-std),
    color var(--d-fast) var(--ease-std);
}
.card__size:hover,
.card__size:focus-visible {
  background: var(--c-ink);
  color: var(--c-on-ink);
}
.card__size:focus-visible {
  outline-offset: 0;
}
.card__plus {
  position: absolute;
  right: var(--s-2);
  bottom: var(--s-2);
  display: none;
  place-items: center;
  width: 36px;
  height: 36px;
  border: none;
  border-radius: var(--r-md);
  background: var(--c-surface);
  color: var(--c-ink);
  cursor: pointer;
}
.card:focus-within .card__quick,
.is-touch-open .card__quick {
  transform: translateY(0);
}

@media (hover: hover) {
  .card:hover {
    transform: translateY(-2px);
  }
  .card:hover .card__media {
    border-color: var(--c-border-strong);
  }
  .card:hover .card__figure {
    transform: scale(1.03);
  }
  .card:hover .card__quick {
    transform: translateY(0);
  }
}
@media (hover: none) {
  .card__plus {
    display: grid;
  }
  /* Touch: the + button toggles the bar; it sits above the bar when open. */
  .is-touch-open .card__plus {
    bottom: calc(var(--s-2) + 56px);
  }
  .card__plus {
    z-index: 1;
    transition: bottom var(--d-base) var(--ease-out);
  }
  .card__quick-label {
    display: none;
  }
}
@media (prefers-reduced-motion: reduce) {
  .card:hover {
    transform: none;
  }
}

.card__body {
  display: flex;
  flex-direction: column;
  gap: var(--s-1);
  padding-top: var(--s-3);
}
.card__meta {
  display: flex;
  justify-content: space-between;
  gap: var(--s-2);
  min-width: 0;
}
.card__cat {
  color: var(--c-muted);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.card__sku {
  flex-shrink: 0;
  color: var(--c-faint);
}
.card__name {
  overflow: hidden;
  font-size: 15px;
  line-height: 22px;
  font-weight: 500;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.card__link {
  color: var(--c-ink);
}
.card__link:hover {
  color: var(--c-ink);
}
.card__price {
  font-size: 15px;
  line-height: 20px;
  font-weight: 600;
}
</style>
