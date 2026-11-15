<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, ref, watch } from 'vue'
import { RouterLink, useRouter } from 'vue-router'
import { get, post, ApiError } from '@/api/client'
import { useFetch } from '@/composables/useFetch'
import { useAuth } from '@/stores/auth'
import { useCartStore, MAX_LINE_QTY } from '@/stores/cart'
import { useBagActions } from '@/composables/useBagActions'
import { formatDate, formatPrice } from '@/utils/format'
import { SIZES, stockState, type Size } from '@/utils/product'
import { hasFinePointer, prefersReducedMotion } from '@/utils/motion'
import { MORPH_NAME, morphActive, morphProductId, recallProduct } from '@/utils/pageMorph'
import { vReveal } from '@/directives/motion'
import type { Paginated, Product, Review } from '@/types'
import GarmentFigure, { type GarmentView } from '@/components/GarmentFigure.vue'
import ProductImage from '@/components/ProductImage.vue'
import QuantityStepper from '@/components/QuantityStepper.vue'
import AccordionItem from '@/components/AccordionItem.vue'
import StarRating from '@/components/StarRating.vue'
import SizeGuideModal from '@/components/SizeGuideModal.vue'

const props = defineProps<{ id: string }>()
const router = useRouter()
const auth = useAuth()
const cart = useCartStore()
const bag = useBagActions()

/* ---------- Product ---------- */
const {
  data: fetched,
  status,
  error,
  errorStatus,
  reload,
} = useFetch<Product>(() => get(`/api/v1/products/${props.id}/`))

/* Quem chega por um card já traz nome, preço e imagem: o detalhe abre com isso e a
   resposta da API (stock atual, attributes) substitui-o assim que chega. */
const preview = recallProduct(Number(props.id))
const product = computed<Product | null>(() => fetched.value ?? preview)

const stock = computed(() => product.value?.stock ?? 0)
const state = computed(() => stockState({ stock: stock.value }))
const maxQty = computed(() => Math.max(1, Math.min(stock.value, MAX_LINE_QTY)))

const attributes = computed<[string, string][]>(() => {
  const attrs = product.value?.attributes
  if (!attrs || typeof attrs !== 'object') return []
  return Object.entries(attrs).map(([k, v]) => [k, typeof v === 'string' ? v : JSON.stringify(v)])
})

/* ---------- Gallery ---------- */
const VIEWS: readonly { id: GarmentView; label: string }[] = [
  { id: 'front', label: 'Frente' },
  { id: 'back', label: 'Costas' },
  { id: 'detail', label: 'Tecido' },
]
const view = ref<GarmentView>('front')
const zoomOrigin = ref('50% 50%')
const zooming = ref(false)
const canZoom = hasFinePointer() && !prefersReducedMotion()
const tabs = ref<HTMLButtonElement[]>([])

/** Setas, Home e End percorrem as vistas (padrão tablist com foco itinerante). */
function onTabKey(e: KeyboardEvent, index: number): void {
  const last = VIEWS.length - 1
  let next = -1
  if (e.key === 'ArrowRight' || e.key === 'ArrowDown') next = index === last ? 0 : index + 1
  else if (e.key === 'ArrowLeft' || e.key === 'ArrowUp') next = index === 0 ? last : index - 1
  else if (e.key === 'Home') next = 0
  else if (e.key === 'End') next = last
  const target = VIEWS[next]
  if (!target) return
  e.preventDefault()
  view.value = target.id
  void nextTick(() => tabs.value[next]?.focus())
}

function onZoomMove(e: PointerEvent): void {
  if (!canZoom || e.pointerType !== 'mouse') return
  const rect = (e.currentTarget as HTMLElement).getBoundingClientRect()
  const x = ((e.clientX - rect.left) / rect.width) * 100
  const y = ((e.clientY - rect.top) / rect.height) * 100
  zoomOrigin.value = `${x.toFixed(1)}% ${y.toFixed(1)}%`
  zooming.value = true
}

/* O palco recebe o nome da transição partilhada só enquanto o card se transforma nele. */
const morphing = computed(() => morphActive.value && morphProductId.value === Number(props.id))
const stageStyle = computed(() => (morphing.value ? { viewTransitionName: MORPH_NAME } : undefined))

/* ---------- Purchase ---------- */
const size = ref<Size>('M')
const quantity = ref(1)
const justAdded = ref(false)
const sizeGuideOpen = ref(false)
let addedTimer: ReturnType<typeof setTimeout> | undefined

watch(maxQty, (max) => {
  if (quantity.value > max) quantity.value = max
})

function addToBag(): void {
  if (!product.value) return
  if (bag.add(product.value, size.value, quantity.value)) {
    justAdded.value = true
    clearTimeout(addedTimer)
    addedTimer = setTimeout(() => (justAdded.value = false), 1500)
  }
}

function buyNow(): void {
  if (!product.value) return
  cart.addItem(product.value, size.value, quantity.value)
  void router.push({ name: 'new-order' })
}

/* Sticky mobile CTA once the main button scrolls out of view. */
const ctaEl = ref<HTMLElement | null>(null)
const ctaVisible = ref(true)
let observer: IntersectionObserver | null = null

watch(ctaEl, (el) => {
  observer?.disconnect()
  if (!el || typeof IntersectionObserver === 'undefined') return
  observer = new IntersectionObserver(([entry]) => {
    ctaVisible.value = entry?.isIntersecting ?? true
  })
  observer.observe(el)
})

onBeforeUnmount(() => {
  observer?.disconnect()
  clearTimeout(addedTimer)
})

/* ---------- Reviews ---------- */
const {
  data: reviewsData,
  status: reviewsStatus,
  reload: reloadReviews,
} = useFetch<Paginated<Review>>(() => get('/api/v1/reviews/', { product: Number(props.id) }))

const reviews = computed(() => reviewsData.value?.results ?? [])
const reviewCount = computed(() => reviewsData.value?.count ?? 0)
const average = computed(() => {
  if (!reviews.value.length) return 0
  return reviews.value.reduce((s, r) => s + (r.rating ?? 0), 0) / reviews.value.length
})
const breakdown = computed(() =>
  [5, 4, 3, 2, 1].map((stars) => {
    const n = reviews.value.filter((r) => r.rating === stars).length
    return { stars, n, pct: reviews.value.length ? (n / reviews.value.length) * 100 : 0 }
  }),
)
const isPartial = computed(() => reviewCount.value > reviews.value.length)

const newRating = ref(5)
const newTitle = ref('')
const newComment = ref('')
const submittingReview = ref(false)
const reviewMessage = ref<string | null>(null)
const reviewError = ref<string | null>(null)

async function submitReview(): Promise<void> {
  if (submittingReview.value || !newTitle.value.trim() || !newComment.value.trim()) return
  submittingReview.value = true
  reviewMessage.value = null
  reviewError.value = null
  try {
    await post('/api/v1/reviews/', {
      product: Number(props.id),
      rating: newRating.value,
      title: newTitle.value.trim(),
      comment: newComment.value.trim(),
    })
    reviewMessage.value = 'Obrigado. A tua avaliação foi publicada.'
    newTitle.value = ''
    newComment.value = ''
    newRating.value = 5
    await reloadReviews()
  } catch (e) {
    if (e instanceof ApiError) {
      const p = e.problem
      const first = (v: unknown): string | null =>
        Array.isArray(v) && v.length ? String(v[0]) : typeof v === 'string' ? v : null
      reviewError.value =
        first(p?.non_field_errors) ??
        first(p?.product) ??
        (e.status === 403
          ? 'Só clientes que compraram este artigo podem avaliá-lo.'
          : e.message || 'Não foi possível submeter a avaliação.')
    } else {
      reviewError.value = 'Sem ligação ao servidor.'
    }
  } finally {
    submittingReview.value = false
  }
}
</script>

<template>
  <div class="pdp container">
    <!-- Loading skeleton: mirrors the final geometry -->
    <div v-if="status === 'loading' && !product" class="pdp__layout" aria-busy="true">
      <div class="gallery gallery--sk" aria-hidden="true">
        <div class="skeleton pdp__sk-media" />
      </div>
      <div class="pdp__sk-panel" aria-hidden="true">
        <div class="skeleton" style="width: 40%; height: 12px" />
        <div class="skeleton" style="width: 90%; height: 64px" />
        <div class="skeleton" style="width: 30%; height: 28px" />
        <div class="pdp__sk-sizes">
          <div v-for="n in 5" :key="n" class="skeleton pdp__sk-size" />
        </div>
        <div class="skeleton" style="height: 56px" />
        <div class="skeleton" style="height: 56px" />
      </div>
    </div>

    <div v-else-if="status === 'error' && errorStatus === 404" class="state-block">
      <h3>Artigo não encontrado</h3>
      <p>Este artigo pode ter sido removido ou o link está incorreto.</p>
      <RouterLink :to="{ name: 'products' }" class="btn btn--secondary">Voltar ao catálogo</RouterLink>
    </div>

    <div v-else-if="status === 'error'" class="state-block">
      <h3>Não foi possível carregar o artigo</h3>
      <p>{{ error }}</p>
      <button type="button" class="btn btn--secondary" @click="reload">Tentar novamente</button>
    </div>

    <template v-else-if="product">
      <div class="pdp__layout">
        <!-- Gallery -->
        <div class="gallery" :class="{ 'is-morphing': morphing }">
          <div
            id="gallery-panel"
            class="gallery__stage"
            :class="{ 'is-zooming': zooming, 'can-zoom': canZoom }"
            :style="stageStyle"
            role="tabpanel"
            :aria-label="`${product.name}: ${VIEWS.find((v) => v.id === view)?.label}`"
            :data-cursor="canZoom ? 'Zoom' : undefined"
            @pointermove="onZoomMove"
            @pointerleave="zooming = false"
          >
            <div class="gallery__zoom" :style="{ transformOrigin: zoomOrigin }">
              <Transition name="view" mode="out-in">
                <div :key="view" class="gallery__figure">
                  <!-- A foto é a vista frontal; costas/detalhe continuam procedurais · the photo is the front view -->
                  <ProductImage v-if="view === 'front'" :product="product" eager />
                  <GarmentFigure v-else :seed="product.id" :view="view" />
                </div>
              </Transition>
            </div>
          </div>

          <div class="gallery__thumbs" role="tablist" aria-label="Vistas do artigo" aria-orientation="vertical">
            <button
              v-for="(v, i) in VIEWS"
              :key="v.id"
              :ref="(el) => { if (el) tabs[i] = el as HTMLButtonElement }"
              type="button"
              role="tab"
              class="gallery__thumb"
              aria-controls="gallery-panel"
              :aria-selected="view === v.id"
              :tabindex="view === v.id ? 0 : -1"
              @click="view = v.id"
              @keydown="onTabKey($event, i)"
            >
              <span class="gallery__thumb-img">
                <ProductImage v-if="v.id === 'front'" :product="product" variant="thumb" />
                <GarmentFigure v-else :seed="product.id" :view="v.id" />
              </span>
              <span class="gallery__thumb-label micro">{{ v.label }}</span>
            </button>
          </div>
        </div>

        <!-- Purchase panel -->
        <div class="panel">
          <nav class="crumbs" aria-label="Breadcrumb">
            <ol>
              <li><RouterLink :to="{ name: 'products' }">Início</RouterLink></li>
              <li><RouterLink :to="{ name: 'products', hash: '#catalogo' }">Catálogo</RouterLink></li>
              <li>
                <RouterLink :to="{ name: 'products', query: { category: String(product.category) }, hash: '#catalogo' }">
                  {{ product.category_name }}
                </RouterLink>
              </li>
              <li aria-current="page">{{ product.name }}</li>
            </ol>
          </nav>

          <h1 class="panel__title">{{ product.name }}</h1>

          <div class="panel__buy">
            <p class="panel__price num">{{ formatPrice(product.price) }}</p>
            <span v-if="product.sku" class="mono panel__sku">{{ product.sku }}</span>
          </div>
          <p class="panel__tax">IVA incluído · Envio gratuito acima de 75€</p>

          <p v-if="state === 'ok'" class="stock stock--ok">
            <span class="stock__dot" aria-hidden="true" /> Em stock
          </p>
          <p v-else-if="state === 'low'" class="stock stock--low" role="status">
            Apenas <strong class="num">{{ stock }}</strong>
            {{ stock === 1 ? 'unidade disponível' : 'unidades disponíveis' }} — compra antes que esgote
          </p>
          <p v-else class="stock stock--out" role="status">Esgotado</p>

          <div class="sizes">
            <div class="sizes__head">
              <span id="size-label" class="sizes__label">
                Tamanho: <strong>{{ size }}</strong>
              </span>
              <button type="button" class="text-btn" @click="sizeGuideOpen = true">Guia de tamanhos</button>
            </div>
            <div class="sizes__grid" role="radiogroup" aria-labelledby="size-label">
              <label v-for="s in SIZES" :key="s" class="size" :class="{ 'is-selected': size === s }">
                <input v-model="size" type="radio" name="size" :value="s" class="sr-only" />
                {{ s }}
              </label>
            </div>
          </div>

          <div v-if="state !== 'out'" class="qty">
            <span class="sizes__label">Quantidade</span>
            <QuantityStepper v-model="quantity" :max="maxQty" label="Quantidade" />
          </div>

          <div ref="ctaEl" class="ctas">
            <button
              type="button"
              class="btn btn--primary btn--lg btn--block"
              :disabled="state === 'out'"
              @click="addToBag"
            >
              <template v-if="state === 'out'">Esgotado</template>
              <template v-else-if="justAdded">
                Adicionado
                <svg width="14" height="14" viewBox="0 0 14 14" aria-hidden="true">
                  <path d="M2.5 7.5l3 3 6-7" fill="none" stroke="currentColor" stroke-width="1.6" />
                </svg>
              </template>
              <template v-else>Adicionar ao saco</template>
            </button>
            <button
              v-if="state !== 'out'"
              type="button"
              class="btn btn--secondary btn--lg btn--block"
              @click="buyNow"
            >
              Comprar já
            </button>
          </div>

          <div class="accordions">
            <AccordionItem title="Descrição e ajuste" open>
              <p v-if="product.description" class="prose">{{ product.description }}</p>
              <p v-else-if="!attributes.length" class="prose prose--muted">
                Este artigo ainda não tem descrição.
              </p>
              <dl v-if="attributes.length" class="attrs">
                <template v-for="[k, v] in attributes" :key="k">
                  <dt>{{ k }}</dt>
                  <dd>{{ v }}</dd>
                </template>
              </dl>
            </AccordionItem>
            <AccordionItem title="Composição e cuidados">
              <ul class="care">
                <li>100% algodão orgânico, 240 g/m²</li>
                <li>Lavar a 30° com cores semelhantes</li>
                <li>Não usar máquina de secar</li>
                <li>Engomar do avesso a temperatura média</li>
              </ul>
            </AccordionItem>
            <AccordionItem title="Envios e devoluções">
              <p class="prose">
                Entrega em 2–4 dias úteis em Portugal continental. Envio gratuito em encomendas
                acima de 75€; abaixo disso, 4,90€. Devoluções gratuitas até 30 dias após a entrega.
              </p>
            </AccordionItem>
          </div>
        </div>
      </div>

      <!-- Reviews -->
      <section class="reviews" aria-labelledby="reviews-title">
        <aside class="reviews__summary">
          <h2 id="reviews-title" v-reveal="'lines'" class="reviews__title">Avaliações</h2>
          <template v-if="reviewsStatus === 'loading' && !reviewsData">
            <div class="skeleton" style="width: 96px; height: 64px" aria-hidden="true" />
          </template>
          <template v-else-if="reviews.length">
            <p class="reviews__avg num">{{ average.toFixed(1).replace('.', ',') }}</p>
            <StarRating :model-value="average" readonly :size="18" />
            <p class="reviews__count">
              {{ reviewCount }} {{ reviewCount === 1 ? 'avaliação' : 'avaliações' }}
              <template v-if="isPartial"><br />Baseado nas {{ reviews.length }} mais recentes</template>
            </p>
            <ul class="breakdown">
              <li v-for="row in breakdown" :key="row.stars" class="breakdown__row">
                <span class="num">
                  {{ row.stars }}<span class="sr-only"> {{ row.stars === 1 ? 'estrela' : 'estrelas' }}</span>
                </span>
                <span class="breakdown__track"><span class="breakdown__fill" :style="{ width: `${row.pct}%` }" /></span>
                <span class="num breakdown__n">{{ row.n }}</span>
              </li>
            </ul>
          </template>
          <p v-else class="reviews__count">Ainda sem avaliações.</p>
        </aside>

        <div class="reviews__main">
          <ul v-if="reviews.length" class="review-list">
            <li v-for="rev in reviews" :key="rev.id" v-reveal class="review">
              <div class="review__top">
                <StarRating :model-value="rev.rating ?? 0" readonly :size="14" />
                <time class="review__date" :datetime="rev.created_at">{{ formatDate(rev.created_at) }}</time>
              </div>
              <h3 v-if="rev.title" class="review__title">{{ rev.title }}</h3>
              <p v-if="rev.comment" class="review__body">{{ rev.comment }}</p>
              <p class="review__author">
                {{ rev.customer_username }} ·
                <span class="review__verified">
                  <svg width="12" height="12" viewBox="0 0 14 14" aria-hidden="true">
                    <path d="M2.5 7.5l3 3 6-7" fill="none" stroke="currentColor" stroke-width="1.6" />
                  </svg>
                  Compra verificada
                </span>
              </p>
            </li>
          </ul>
          <p v-else-if="reviewsStatus !== 'loading'" class="reviews__empty">
            Sê o primeiro a avaliar esta peça.
          </p>

          <div v-if="auth.isLoggedIn" class="review-form">
            <h3 class="review-form__title">Escreve uma avaliação</h3>
            <p v-if="reviewMessage" class="banner banner--success" role="status">{{ reviewMessage }}</p>
            <p v-if="reviewError" class="banner banner--error" role="alert">{{ reviewError }}</p>
            <form @submit.prevent="submitReview">
              <div class="field">
                <span class="field__label">Classificação</span>
                <StarRating v-model="newRating" :size="20" label="Classificação" />
              </div>
              <div class="field">
                <label for="rev-title" class="field__label">Título</label>
                <input
                  id="rev-title"
                  v-model="newTitle"
                  type="text"
                  class="input"
                  maxlength="120"
                  placeholder="Ex: Corte impecável"
                  required
                />
              </div>
              <div class="field">
                <label for="rev-comment" class="field__label">Comentário</label>
                <textarea
                  id="rev-comment"
                  v-model="newComment"
                  class="input"
                  rows="4"
                  placeholder="Como te assenta, o tecido, o tamanho que escolheste…"
                  required
                />
              </div>
              <button type="submit" class="btn btn--primary" :disabled="submittingReview" :aria-busy="submittingReview">
                {{ submittingReview ? 'A submeter…' : 'Submeter avaliação' }}
              </button>
            </form>
          </div>
          <p v-else class="review-login">
            <RouterLink :to="{ name: 'login', query: { next: `/products/${props.id}` } }">
              Inicia sessão
            </RouterLink>
            para avaliar este artigo.
          </p>
        </div>
      </section>

      <!-- Sticky mobile CTA -->
      <Transition name="sticky">
        <div v-if="!ctaVisible && state !== 'out'" class="sticky-cta">
          <div class="sticky-cta__info">
            <span class="sticky-cta__name">{{ product.name }}</span>
            <span class="num sticky-cta__price">{{ formatPrice(product.price) }} · {{ size }}</span>
          </div>
          <button type="button" class="btn btn--primary" @click="addToBag">Adicionar ao saco</button>
        </div>
      </Transition>

      <SizeGuideModal :open="sizeGuideOpen" :highlight="size" @close="sizeGuideOpen = false" />
    </template>
  </div>
</template>

<style scoped>
.pdp {
  padding-top: var(--s-6);
}
.pdp__layout {
  display: grid;
  grid-template-columns: minmax(0, 7fr) minmax(0, 4fr);
  column-gap: clamp(32px, 7vw, 128px);
  align-items: start;
}

/* Skeleton */
.pdp__sk-media {
  aspect-ratio: 4 / 5;
}
.pdp__sk-panel {
  display: flex;
  flex-direction: column;
  gap: var(--s-5);
  padding-top: var(--s-8);
}
.pdp__sk-sizes {
  display: flex;
  gap: var(--s-2);
}
.pdp__sk-size {
  width: 52px;
  height: 52px;
}

/* ---------- Gallery ---------- */
.gallery {
  position: sticky;
  top: calc(var(--header-h) + var(--s-6));
  display: grid;
  grid-template-columns: 72px minmax(0, 1fr);
  gap: var(--s-4);
  align-items: start;
}
.gallery--sk {
  grid-template-columns: minmax(0, 1fr);
  padding-left: calc(72px + var(--s-4));
}
.gallery__stage {
  position: relative;
  grid-column: 2;
  grid-row: 1;
  aspect-ratio: 4 / 5;
  /* Cabe sempre no ecrã: a galeria fixa nunca fica mais alta do que a janela. */
  max-height: calc(100vh - var(--header-h) - var(--s-12));
  width: 100%;
  overflow: hidden;
  background: var(--c-media);
  /* A moldura abre de baixo para cima; durante a transição partilhada fica quieta. */
  animation: stage-in 1000ms var(--ease-out) both;
}
.is-morphing .gallery__stage {
  animation: none;
}
@keyframes stage-in {
  from {
    clip-path: inset(100% 0 0 0);
  }
  to {
    clip-path: inset(0 0 0 0);
  }
}
.gallery__stage.can-zoom {
  cursor: zoom-in;
}
.gallery__zoom {
  position: absolute;
  inset: 0;
  transition: transform 700ms var(--ease-out);
}
.gallery__stage.is-zooming .gallery__zoom {
  transform: scale(1.9);
}
.gallery__figure {
  position: absolute;
  inset: 0;
  display: grid;
  place-items: center;
  padding: 4% 13%;
}
.gallery__figure :deep(.garment) {
  max-height: 100%;
  filter: drop-shadow(0 28px 24px var(--c-shadow));
}
.gallery__figure:has(.product-image) {
  padding: 0;
}
.gallery__figure :deep(.product-image__img) {
  object-fit: cover;
}
.view-enter-active {
  transition:
    opacity 320ms var(--ease-std),
    transform 520ms var(--ease-out);
}
.view-leave-active {
  transition: opacity 140ms var(--ease-in);
}
.view-enter-from {
  opacity: 0;
  transform: scale(1.04);
}
.view-leave-to {
  opacity: 0;
}

.gallery__thumbs {
  grid-column: 1;
  grid-row: 1;
  display: flex;
  flex-direction: column;
  gap: var(--s-3);
}
.gallery__thumb {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: var(--s-1);
  padding: 0;
  border: none;
  background: none;
  cursor: pointer;
}
.gallery__thumb-img {
  display: grid;
  place-items: center;
  width: 72px;
  height: 90px;
  padding: var(--s-2);
  overflow: hidden;
  background: var(--c-media);
  box-shadow: inset 0 0 0 1px transparent;
  opacity: 0.6;
  transition:
    opacity var(--d-base) var(--ease-std),
    box-shadow var(--d-base) var(--ease-std);
}
.gallery__thumb:hover .gallery__thumb-img {
  opacity: 1;
}
.gallery__thumb[aria-selected='true'] .gallery__thumb-img {
  opacity: 1;
  box-shadow: inset 0 0 0 1px var(--c-night);
}
.gallery__thumb-label {
  color: var(--c-muted);
}
.gallery__thumb[aria-selected='true'] .gallery__thumb-label {
  color: var(--c-ink);
}

/* ---------- Panel ---------- */
.panel {
  padding-top: var(--s-2);
}
.crumbs ol {
  list-style: none;
  display: flex;
  flex-wrap: wrap;
  gap: 0 var(--s-2);
  font-size: var(--t-caption);
  color: var(--c-muted);
}
.crumbs li {
  display: inline-flex;
  align-items: center;
  min-height: 32px;
}
.crumbs li + li::before {
  content: '/';
  margin-right: var(--s-2);
  color: var(--c-faint);
}
.crumbs a {
  display: inline-flex;
  align-items: center;
  min-height: 32px;
  color: var(--c-muted);
}
.crumbs a:hover {
  color: var(--c-ink);
  text-decoration: underline;
}
.crumbs [aria-current] {
  color: var(--c-ink);
}
.panel__title {
  margin-top: var(--s-5);
  font-family: var(--font-display);
  font-size: var(--t-h1);
  font-weight: 400;
  line-height: 0.98;
  letter-spacing: -0.03em;
  text-wrap: balance;
  overflow-wrap: anywhere;
}
.panel__buy {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: var(--s-4);
  margin-top: var(--s-6);
}
.panel__price {
  font-size: 1.625rem;
  line-height: 1.2;
  font-weight: 500;
  letter-spacing: -0.01em;
}
.panel__sku {
  color: var(--c-muted);
}
.panel__tax {
  margin-top: var(--s-1);
  font-size: var(--t-caption);
  color: var(--c-muted);
}

.stock {
  margin-top: var(--s-5);
  font-size: var(--t-small);
  line-height: 20px;
}
.stock--ok {
  display: flex;
  align-items: center;
  gap: var(--s-2);
  color: var(--c-ink-2);
}
.stock__dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  background: var(--c-positive);
}
.stock--low,
.stock--out {
  padding: var(--s-3) var(--s-4);
}
.stock--low {
  background: var(--c-caution-tint);
  color: var(--c-caution);
}
.stock--out {
  background: var(--c-negative-tint);
  color: var(--c-negative);
  font-weight: 500;
}

/* Tamanho e compra: sem animações de entrada, respondem ao primeiro toque. */
.sizes {
  margin-top: var(--s-8);
  padding-top: var(--s-6);
  border-top: 1px solid var(--c-border);
}
.sizes__head {
  display: flex;
  justify-content: space-between;
  align-items: baseline;
  margin-bottom: var(--s-3);
}
.sizes__label {
  font-size: var(--t-small);
  color: var(--c-ink-2);
}
.sizes__grid {
  display: grid;
  grid-template-columns: repeat(5, minmax(0, 1fr));
  gap: var(--s-2);
}
.size {
  display: grid;
  place-items: center;
  height: 52px;
  border: 1px solid var(--c-border-strong);
  background: transparent;
  font-size: var(--t-caption);
  font-weight: 600;
  letter-spacing: 0.06em;
  cursor: pointer;
  transition:
    background-color var(--d-fast) var(--ease-std),
    border-color var(--d-fast) var(--ease-std),
    color var(--d-fast) var(--ease-std);
}
.size:hover {
  border-color: var(--c-ink);
}
.size.is-selected {
  background: var(--c-ink);
  border-color: var(--c-ink);
  color: var(--c-on-ink);
}
.size:has(input:focus-visible) {
  outline: 2px solid var(--c-focus);
  outline-offset: 3px;
}

.qty {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: var(--s-3);
  margin-top: var(--s-5);
}
.ctas {
  display: flex;
  flex-direction: column;
  gap: var(--s-2);
  margin-top: var(--s-6);
}
.accordions {
  margin-top: var(--s-10);
}
.prose {
  max-width: 60ch;
}
.prose--muted {
  color: var(--c-muted);
}
.attrs {
  display: grid;
  grid-template-columns: max-content 1fr;
  gap: var(--s-1) var(--s-4);
  margin-top: var(--s-4);
  font-size: var(--t-caption);
}
.attrs dt {
  color: var(--c-muted);
  text-transform: capitalize;
}
.care {
  padding-left: var(--s-4);
  display: grid;
  gap: var(--s-1);
}

/* ---------- Reviews ---------- */
.reviews {
  display: grid;
  grid-template-columns: minmax(0, 4fr) minmax(0, 7fr);
  column-gap: clamp(32px, 7vw, 128px);
  margin-top: var(--space-section);
  padding-top: var(--s-10);
  border-top: 1px solid var(--c-ink);
}
.reviews__title {
  font-family: var(--font-display);
  font-size: var(--t-display);
  font-weight: 400;
  line-height: 0.95;
  letter-spacing: -0.03em;
  margin-bottom: var(--s-8);
}
.reviews__avg {
  font-family: var(--font-display);
  font-size: 4.5rem;
  line-height: 1;
  font-weight: 400;
  letter-spacing: -0.03em;
  margin-bottom: var(--s-3);
}
.reviews__count {
  margin-top: var(--s-2);
  font-size: var(--t-caption);
  line-height: 20px;
  color: var(--c-muted);
}
.breakdown {
  list-style: none;
  display: grid;
  gap: var(--s-2);
  max-width: 320px;
  margin-top: var(--s-6);
}
.breakdown__row {
  display: grid;
  grid-template-columns: 16px 1fr 24px;
  align-items: center;
  gap: var(--s-3);
  font-size: var(--t-caption);
}
.breakdown__track {
  height: 2px;
  background: var(--c-border);
  overflow: hidden;
}
.breakdown__fill {
  display: block;
  height: 100%;
  background: var(--c-ink);
}
.breakdown__n {
  text-align: right;
  color: var(--c-muted);
}
.review-list {
  list-style: none;
}
.review {
  padding: var(--s-6) 0;
  border-bottom: 1px solid var(--c-border);
}
.review:first-child {
  padding-top: 0;
}
.review__top {
  display: flex;
  justify-content: space-between;
  align-items: center;
}
.review__date {
  font-size: var(--t-caption);
  color: var(--c-muted);
}
.review__title {
  margin-top: var(--s-3);
  font-family: var(--font-display);
  font-size: var(--t-h3);
  font-weight: 400;
  line-height: 1.2;
}
.review__body {
  margin-top: var(--s-2);
  color: var(--c-ink-2);
  max-width: 65ch;
}
.review__author {
  margin-top: var(--s-3);
  font-size: var(--t-caption);
  color: var(--c-muted);
}
.review__verified {
  display: inline-flex;
  align-items: center;
  gap: var(--s-1);
  color: var(--c-positive);
}
.reviews__empty,
.review-login {
  color: var(--c-muted);
}
.review-login a {
  color: var(--c-ink);
  text-decoration: underline;
}
.review-login {
  margin-top: var(--s-8);
}
.review-form {
  margin-top: var(--s-10);
  max-width: 560px;
}
.review-form__title {
  font-family: var(--font-display);
  font-size: var(--t-h3);
  font-weight: 400;
  line-height: 1.2;
  margin-bottom: var(--s-4);
}
.review-form form {
  display: flex;
  flex-direction: column;
  gap: var(--s-5);
  margin-top: var(--s-4);
}
.review-form .btn {
  align-self: flex-start;
}

/* Sticky CTA */
.sticky-cta {
  display: none;
}

@media (max-width: 1000px) {
  .pdp__layout,
  .reviews {
    grid-template-columns: minmax(0, 1fr);
    row-gap: var(--s-8);
  }
  .gallery {
    position: static;
    grid-template-columns: minmax(0, 1fr);
  }
  .gallery--sk {
    padding-left: 0;
  }
  .gallery__stage,
  .gallery__thumbs {
    grid-column: 1;
  }
  .gallery__stage {
    max-height: none;
  }
  .gallery__thumbs {
    grid-row: 2;
    flex-direction: row;
  }
  .crumbs li,
  .crumbs a {
    min-height: 44px;
  }
  .sticky-cta {
    position: fixed;
    left: 0;
    right: 0;
    bottom: 0;
    z-index: 30;
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: var(--s-4);
    min-height: 68px;
    padding: var(--s-2) var(--gutter);
    background: var(--c-surface);
    border-top: 1px solid var(--c-border);
  }
  .sticky-cta__info {
    display: flex;
    flex-direction: column;
    min-width: 0;
  }
  .sticky-cta__name {
    overflow: hidden;
    font-size: var(--t-caption);
    font-weight: 500;
    text-overflow: ellipsis;
    white-space: nowrap;
  }
  .sticky-cta__price {
    font-size: var(--t-caption);
    color: var(--c-muted);
  }
  .sticky-cta .btn {
    flex-shrink: 0;
    padding-inline: var(--s-4);
  }
}
.sticky-enter-active,
.sticky-leave-active {
  transition: transform var(--d-base) var(--ease-out);
}
.sticky-enter-from,
.sticky-leave-to {
  transform: translateY(100%);
}
@media (prefers-reduced-motion: reduce) {
  .gallery__stage {
    animation: none;
  }
  .gallery__zoom,
  .view-enter-active,
  .view-leave-active {
    transition: none;
  }
}
</style>
