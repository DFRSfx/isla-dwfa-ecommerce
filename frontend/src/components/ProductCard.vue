<script setup lang="ts">
import { computed, inject, ref } from 'vue'
import type { Product } from '@/types'
import { formatPrice } from '@/utils/format'
import { badgeFor, CARD_IMAGE_VARIANT, SIZES, stockState, type Size } from '@/utils/product'
import { MORPH_NAME, morphProductId } from '@/utils/pageMorph'
import { vParallax } from '@/directives/motion'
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

/* A grelha decide a resolução da fotografia (destaques pedem a de 1200 px). */
const imageVariant = inject(CARD_IMAGE_VARIANT, 'thumb')

/* Só o card clicado leva o nome da transição partilhada (tem de ser único na página). */
const morphStyle = computed(() =>
  morphProductId.value === props.product.id ? { viewTransitionName: MORPH_NAME } : undefined,
)

function quickAdd(size: Size): void {
  emit('quickAdd', props.product, size)
  touchOpen.value = false
}

function onLinkClick(e: MouseEvent): void {
  // Ctrl/Cmd/Shift + clique: o browser abre o href real num separador novo.
  if (e.metaKey || e.ctrlKey || e.shiftKey) return
  e.preventDefault()
  emit('select', props.product.id)
}
</script>

<template>
  <article
    class="card"
    :class="{ 'is-sold-out': soldOut, 'is-touch-open': touchOpen }"
    @click="emit('select', props.product.id)"
  >
    <div class="card__media" data-cursor="Ver" :style="morphStyle">
      <div v-parallax="3" class="card__drift">
        <div class="card__figure">
          <ProductImage :product="props.product" :variant="imageVariant" />
        </div>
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
          <span class="card__quick-label micro">Adição rápida</span>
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
      <h3 class="card__name" :title="props.product.name">
        <!-- Plain anchor (real href for open-in-new-tab); navigation goes through `select`. -->
        <a :href="href" class="card__link" @click.stop="onLinkClick">
          {{ props.product.name }}
        </a>
      </h3>
      <p class="card__price num">{{ formatPrice(props.product.price) }}</p>
      <p class="card__meta">
        <span class="card__cat">{{ props.product.category_name }}</span>
        <span v-if="props.product.sku" class="mono card__sku">{{ props.product.sku }}</span>
      </p>
    </div>
  </article>
</template>

<style scoped>
.card {
  position: relative;
  display: flex;
  flex-direction: column;
  height: 100%;
  cursor: pointer;
}
.card__media {
  position: relative;
  flex: 1 1 auto;
  aspect-ratio: 4 / 5;
  overflow: hidden;
  background: var(--c-media);
}
.card__drift,
.card__figure {
  position: absolute;
  inset: 0;
}
.card__figure {
  display: grid;
  place-items: center;
  padding: 6% 14%;
  transition: transform 900ms var(--ease-out);
}
.card__figure :deep(.garment) {
  filter: drop-shadow(0 14px 12px var(--c-shadow));
}
.card__figure :deep(.product-image__img) {
  object-fit: cover;
}
/* Fotografia real ocupa a moldura toda; a figura procedural respira dentro dela. */
.card__figure:has(.product-image) {
  padding: 0;
}
.is-sold-out .card__figure {
  opacity: 0.4;
}

.card__badge {
  position: absolute;
  top: var(--s-3);
  left: var(--s-3);
  padding: 5px var(--s-2);
}
.card__badge--new {
  background: var(--c-night);
  color: var(--c-on-night);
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
  left: 0;
  right: 0;
  bottom: 0;
  /* Label above, sizes below: the size row always gets the full width,
     so five sizes fit even on narrow two-column mobile cards. */
  display: flex;
  flex-direction: column;
  gap: var(--s-1);
  padding: var(--s-2);
  background: var(--c-surface);
  transform: translateY(101%);
  transition: transform var(--d-slow) var(--ease-out);
  cursor: default;
}
.card__quick-label {
  padding: 2px var(--s-1) 0;
  color: var(--c-muted);
  white-space: nowrap;
}
.card__sizes {
  display: grid;
  grid-template-columns: repeat(5, minmax(0, 1fr));
  gap: 2px;
}
.card__size {
  min-width: 0;
  height: 44px;
  padding: 0;
  border: none;
  background: transparent;
  color: var(--c-ink);
  font: inherit;
  font-size: var(--t-caption);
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
  outline-offset: -2px;
}
.card__plus {
  position: absolute;
  right: var(--s-2);
  bottom: var(--s-2);
  display: none;
  place-items: center;
  width: 44px;
  height: 44px;
  border: none;
  background: var(--c-surface);
  color: var(--c-ink);
  cursor: pointer;
}
.card:focus-within .card__quick,
.is-touch-open .card__quick {
  transform: translateY(0);
}

@media (hover: hover) {
  .card:hover .card__figure {
    transform: scale(1.045);
  }
  .card:hover .card__quick {
    transform: translateY(0);
  }
  .card:hover .card__link {
    background-size: 100% 1px;
  }
}
@media (hover: none) {
  .card__plus {
    display: grid;
    z-index: 1;
    transition: bottom var(--d-base) var(--ease-out);
  }
  /* Touch: the + button toggles the bar; it sits above the bar when open. */
  .is-touch-open .card__plus {
    bottom: calc(var(--s-2) + 60px);
  }
  .card__quick-label {
    display: none;
  }
}
@media (prefers-reduced-motion: reduce) {
  .card:hover .card__figure {
    transform: none;
  }
}

.card__body {
  display: grid;
  grid-template-columns: minmax(0, 1fr) auto;
  gap: 2px var(--s-3);
  padding-top: var(--s-3);
}
.card__name {
  overflow: hidden;
  font-size: var(--t-body);
  line-height: 1.35;
  font-weight: 500;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.card__link {
  color: var(--c-ink);
  /* Sublinhado que se desenha da esquerda, em vez de um salto de cor. */
  background: linear-gradient(currentColor, currentColor) 0 100% / 0 1px no-repeat;
  transition: background-size var(--d-slow) var(--ease-out);
}
.card__link:hover {
  color: var(--c-ink);
}
.card__price {
  font-size: var(--t-body);
  line-height: 1.35;
  font-weight: 500;
}
.card__meta {
  grid-column: 1 / -1;
  display: flex;
  justify-content: space-between;
  gap: var(--s-2);
  min-width: 0;
  font-size: var(--t-caption);
  color: var(--c-muted);
}
.card__cat {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.card__sku {
  flex-shrink: 0;
  color: var(--c-muted);
}

/* Destaque editorial: a classe vem da grelha (ProductsView). Ocupa duas linhas, por
   isso a moldura estica em vez de seguir a proporção 4/5. */
@media (min-width: 640px) {
  .card.is-feature .card__media {
    aspect-ratio: auto;
    min-height: 0;
  }
  .card.is-feature .card__figure {
    padding: 5% 18%;
  }
  .card.is-feature .card__figure:has(.product-image) {
    padding: 0;
  }
}
.card.is-feature .card__name {
  font-family: var(--font-display);
  font-size: var(--t-h2);
  line-height: 1.05;
  font-weight: 400;
  letter-spacing: -0.02em;
  white-space: normal;
  text-wrap: balance;
}
.card.is-feature .card__price {
  align-self: end;
  font-size: var(--t-lead);
}
</style>
