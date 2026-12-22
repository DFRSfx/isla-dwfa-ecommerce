<script setup lang="ts">
import { computed, onBeforeUnmount, ref, watch } from 'vue'
import { RouterLink, useRouter } from 'vue-router'
import { api, get, post, ApiError } from '@/api/client'
import { useFetch } from '@/composables/useFetch'
import { useAuth } from '@/stores/auth'
import { useCartStore, MAX_LINE_QTY } from '@/stores/cart'
import { useBagActions } from '@/composables/useBagActions'
import { formatDate, formatPrice } from '@/utils/format'
import { SIZES, stockState, type Size } from '@/utils/product'
import type { Problem, Product, ReviewPage } from '@/types'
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
  data: product,
  status,
  error,
  errorStatus,
  reload,
} = useFetch<Product>(() => get(`/api/v1/products/${props.id}/`))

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
const hasPhoto = computed(() => Boolean(product.value?.image_url))
watch(hasPhoto, (value) => {
  if (value) view.value = 'front'
})
const zoomOrigin = ref('50% 50%')
const zooming = ref(false)
const canZoom =
  typeof window !== 'undefined' &&
  typeof window.matchMedia === 'function' &&
  window.matchMedia('(hover: hover) and (prefers-reduced-motion: no-preference)').matches

function onZoomMove(e: PointerEvent): void {
  if (!canZoom || e.pointerType !== 'mouse') return
  const rect = (e.currentTarget as HTMLElement).getBoundingClientRect()
  const x = ((e.clientX - rect.left) / rect.width) * 100
  const y = ((e.clientY - rect.top) / rect.height) * 100
  zoomOrigin.value = `${x.toFixed(1)}% ${y.toFixed(1)}%`
  zooming.value = true
}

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
} = useFetch<ReviewPage>(() => get('/api/v1/reviews/', { product: Number(props.id) }))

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

/* ---------- Moderação de avaliações (papel gestor · M2 ponto 6) ---------- */
const moderatingId = ref<number | null>(null)
const moderationError = ref<string | null>(null)

async function moderateReview(reviewId: number): Promise<void> {
  if (moderatingId.value !== null) return
  if (!window.confirm('Remover esta avaliação como gestor?')) return
  moderatingId.value = reviewId
  moderationError.value = null
  try {
    const { response, error: problem } = await api.DELETE('/api/v1/reviews/{id}/', {
      params: { path: { id: reviewId } },
    })
    if (!response.ok || problem) {
      moderationError.value =
        (problem as unknown as Problem | null)?.detail ?? 'Não foi possível remover a avaliação.'
    } else {
      await reloadReviews()
    }
  } catch {
    moderationError.value = 'Sem ligação ao servidor.'
  } finally {
    moderatingId.value = null
  }
}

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
        first(p?.rating) ??
        first(p?.product) ??
        first(p?.non_field_errors) ??
        p?.detail ??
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
      <div class="skeleton pdp__sk-media" aria-hidden="true" />
      <div class="pdp__sk-panel" aria-hidden="true">
        <div class="skeleton" style="width: 30%; height: 12px" />
        <div class="skeleton" style="width: 80%; height: 36px" />
        <div class="skeleton" style="width: 40%; height: 28px" />
        <div class="pdp__sk-sizes">
          <div v-for="n in 5" :key="n" class="skeleton pdp__sk-size" />
        </div>
        <div class="skeleton" style="height: 52px" />
        <div class="skeleton" style="height: 52px" />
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
        <div class="gallery">
          <div
            class="gallery__stage"
            :class="{ 'is-zooming': zooming, 'can-zoom': canZoom }"
            @pointermove="onZoomMove"
            @pointerleave="zooming = false"
          >
            <div class="gallery__figure" :style="{ transformOrigin: zoomOrigin }">
              <!-- Com foto real mostra apenas a fotografia; sem foto, mantém as 3 vistas procedurais. -->
              <ProductImage v-if="hasPhoto || view === 'front'" :product="product" />
              <GarmentFigure v-else :seed="product.id" :view="view" />
            </div>
          </div>
          <div v-if="!hasPhoto" class="gallery__thumbs" role="tablist" aria-label="Vistas do artigo">
            <button
              v-for="v in VIEWS"
              :key="v.id"
              type="button"
              role="tab"
              class="gallery__thumb"
              :aria-selected="view === v.id"
              @click="view = v.id"
            >
              <span class="gallery__thumb-img">
                <ProductImage v-if="v.id === 'front'" :product="product" variant="thumb" />
                <GarmentFigure v-else :seed="product.id" :view="v.id" />
              </span>
              <span class="gallery__thumb-label kicker">{{ v.label }}</span>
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

          <p class="kicker panel__cat">{{ product.category_name }}</p>
          <h1 class="panel__title">{{ product.name }}</h1>
          <span v-if="product.sku" class="mono panel__sku">SKU {{ product.sku }}</span>

          <p class="panel__price num">{{ formatPrice(product.price) }}</p>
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
              <template v-else-if="justAdded">Adicionado ✓</template>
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
              <p v-else class="prose">
                Corte oversized com ombro descaído e comprimento ligeiramente acima da anca. Gola
                canelada que mantém a forma lavagem após lavagem.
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
          <h2 id="reviews-title" class="reviews__title">Avaliações</h2>
          <template v-if="reviewsStatus === 'loading' && !reviewsData">
            <div class="skeleton" style="width: 96px; height: 48px" aria-hidden="true" />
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
                <span class="num">{{ row.stars }} ★</span>
                <span class="breakdown__track"><span class="breakdown__fill" :style="{ width: `${row.pct}%` }" /></span>
                <span class="num breakdown__n">{{ row.n }}</span>
              </li>
            </ul>
          </template>
          <p v-else class="reviews__count">Ainda sem avaliações.</p>
        </aside>

        <div class="reviews__main">
          <p v-if="moderationError" class="banner banner--error" role="alert">{{ moderationError }}</p>
          <ul v-if="reviews.length" class="review-list">
            <li v-for="rev in reviews" :key="rev.id" class="review">
              <div class="review__top">
                <StarRating :model-value="rev.rating ?? 0" readonly :size="14" />
                <time class="review__date" :datetime="rev.created_at">{{ formatDate(rev.created_at) }}</time>
              </div>
              <h3 v-if="rev.title" class="review__title">{{ rev.title }}</h3>
              <p v-if="rev.comment" class="review__body">{{ rev.comment }}</p>
              <div class="review__footer">
                <p class="review__author">
                  {{ rev.customer_username }} · <span class="review__verified">✓ Compra verificada</span>
                </p>
                <button
                  v-if="auth.isGestor"
                  type="button"
                  class="btn btn--danger btn--sm review__mod-btn"
                  :disabled="moderatingId === rev.id"
                  @click="moderateReview(rev.id)"
                >
                  {{ moderatingId === rev.id ? 'A remover…' : 'Remover (moderação)' }}
                </button>
              </div>
            </li>
          </ul>
          <p v-else-if="reviewsStatus !== 'loading'" class="reviews__empty">
            Sê o primeiro a avaliar esta peça.
          </p>

          <div v-if="auth.isLoggedIn && !auth.isGestor" class="review-form">
            <div class="review-form__head">
              <h3 class="review-form__title">Escreve uma avaliação</h3>
              <RouterLink :to="{ name: 'minhas-avaliacoes' }" class="review-form__link">
                Gerir as minhas avaliações →
              </RouterLink>
            </div>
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
          <div v-else-if="auth.isLoggedIn && auth.isGestor" class="review-form review-form--gestor">
            <p class="muted">
              Sessão de gestor: podes moderar avaliações diretamente nos botões acima.
            </p>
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
  padding-top: var(--s-8);
}
.pdp__layout {
  display: grid;
  grid-template-columns: minmax(0, 1.1fr) minmax(0, 0.9fr);
  gap: var(--s-16);
  align-items: start;
}

/* Skeleton */
.pdp__sk-media {
  aspect-ratio: 4 / 5;
  border-radius: var(--r-md);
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
  width: 48px;
  height: 48px;
}

/* Gallery */
.gallery {
  position: sticky;
  top: calc(var(--header-h) + var(--s-8));
}
.gallery__stage {
  position: relative;
  aspect-ratio: 4 / 5;
  overflow: hidden;
  background: var(--c-sunken);
  border-radius: var(--r-md);
}
.gallery__stage.can-zoom {
  cursor: zoom-in;
}
.gallery__figure {
  position: absolute;
  inset: 0;
  display: grid;
  place-items: center;
  padding: 0 11%;
  transition: transform var(--d-base) var(--ease-std);
}
.gallery__stage.is-zooming .gallery__figure {
  transform: scale(1.6);
}
.gallery__thumbs {
  display: flex;
  gap: var(--s-3);
  margin-top: var(--s-3);
}
.gallery__thumb {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: var(--s-2);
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
  background: var(--c-sunken);
  border: 1px solid transparent;
  border-radius: var(--r-sm);
  transition: border-color var(--d-base) var(--ease-std);
}
.gallery__thumb:hover .gallery__thumb-img {
  border-color: var(--c-border-strong);
}
.gallery__thumb[aria-selected='true'] .gallery__thumb-img {
  border-color: var(--c-ink);
}
.gallery__thumb-label {
  color: var(--c-muted);
}
.gallery__thumb[aria-selected='true'] .gallery__thumb-label {
  color: var(--c-ink);
}

/* Panel */
.crumbs ol {
  list-style: none;
  display: flex;
  flex-wrap: wrap;
  gap: var(--s-2);
  font-size: 13px;
  line-height: 20px;
  color: var(--c-muted);
}
.crumbs li + li::before {
  content: '/';
  margin-right: var(--s-2);
  color: var(--c-faint);
}
.crumbs a {
  color: var(--c-muted);
}
.crumbs a:hover {
  color: var(--c-ink);
}
.crumbs [aria-current] {
  color: var(--c-ink);
}
.panel__cat {
  margin-top: var(--s-8);
  color: var(--c-muted);
}
.panel__title {
  margin-top: var(--s-2);
  font-size: clamp(28px, 4vw, 40px);
  line-height: 1.05;
  letter-spacing: -0.025em;
}
.panel__sku {
  display: inline-block;
  margin-top: var(--s-4);
  padding: var(--s-1) var(--s-2);
  border: 1px solid var(--c-border-strong);
  border-radius: var(--r-sm);
  color: var(--c-muted);
}
.panel__price {
  margin-top: var(--s-6);
  font-size: 28px;
  line-height: 32px;
  font-weight: 600;
  letter-spacing: -0.02em;
}
.panel__tax {
  margin-top: var(--s-1);
  font-size: 13px;
  color: var(--c-muted);
}

.stock {
  margin-top: var(--s-6);
  font-size: 14px;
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
  background: var(--c-emerald);
}
.stock--low,
.stock--out {
  padding: var(--s-3) var(--s-4);
  border-radius: var(--r-md);
}
.stock--low {
  background: var(--c-amber-tint);
  color: var(--c-amber);
}
.stock--out {
  background: var(--c-ruby-tint);
  color: var(--c-ruby);
  font-weight: 500;
}

.sizes {
  margin-top: var(--s-8);
}
.sizes__head {
  display: flex;
  justify-content: space-between;
  align-items: baseline;
  margin-bottom: var(--s-3);
}
.sizes__label {
  font-size: 14px;
  color: var(--c-ink-2);
}
.sizes__grid {
  display: flex;
  gap: var(--s-2);
}
.size {
  display: grid;
  place-items: center;
  width: 48px;
  height: 48px;
  border: 1px solid var(--c-border-strong);
  border-radius: var(--r-md);
  background: var(--c-surface);
  font-size: 13px;
  font-weight: 600;
  cursor: pointer;
  transition:
    background-color var(--d-base) var(--ease-std),
    border-color var(--d-base) var(--ease-std),
    color var(--d-base) var(--ease-std);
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
  outline: 2px solid var(--c-cobalt);
  outline-offset: 2px;
}

.qty {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: var(--s-3);
  margin-top: var(--s-6);
}
.ctas {
  display: flex;
  flex-direction: column;
  gap: var(--s-3);
  margin-top: var(--s-8);
}
.accordions {
  margin-top: var(--s-10);
}
.prose {
  max-width: 60ch;
}
.attrs {
  display: grid;
  grid-template-columns: max-content 1fr;
  gap: var(--s-1) var(--s-4);
  margin-top: var(--s-4);
  font-size: 13px;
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

/* Reviews */
.reviews {
  display: grid;
  grid-template-columns: 320px 1fr;
  gap: var(--s-16);
  margin-top: var(--s-24);
  padding-top: var(--s-16);
  border-top: 1px solid var(--c-border);
}
.reviews__title {
  font-size: 24px;
  line-height: 30px;
  letter-spacing: -0.02em;
  margin-bottom: var(--s-6);
}
.reviews__avg {
  font-size: 48px;
  line-height: 52px;
  font-weight: 600;
  letter-spacing: -0.03em;
  margin-bottom: var(--s-2);
}
.reviews__count {
  margin-top: var(--s-2);
  font-size: 13px;
  line-height: 20px;
  color: var(--c-muted);
}
.breakdown {
  list-style: none;
  display: grid;
  gap: var(--s-2);
  margin-top: var(--s-6);
}
.breakdown__row {
  display: grid;
  grid-template-columns: 32px 1fr 24px;
  align-items: center;
  gap: var(--s-3);
  font-size: 13px;
}
.breakdown__track {
  height: 4px;
  background: var(--c-sunken);
  border-radius: var(--r-sm);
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
  font-size: 13px;
  color: var(--c-muted);
}
.review__title {
  margin-top: var(--s-3);
  font-size: 15px;
  line-height: 22px;
}
.review__body {
  margin-top: var(--s-1);
  color: var(--c-ink-2);
  max-width: 65ch;
}
.review__author {
  font-size: 13px;
  color: var(--c-muted);
}
.review__footer {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: var(--s-2);
  margin-top: var(--s-3);
  flex-wrap: wrap;
}
.review__mod-btn {
  padding: 3px 8px;
  font-size: 12px;
}
.btn--danger {
  background: var(--c-ruby, #dc2626);
  color: #fff;
  border: none;
}
.btn--danger:hover:not(:disabled) {
  background: #b91c1c;
}
.review__verified {
  color: var(--c-emerald);
}
.reviews__empty,
.review-login {
  color: var(--c-muted);
}
.review-login a {
  color: var(--c-cobalt);
  text-decoration: underline;
  text-underline-offset: 3px;
}
.review-login {
  margin-top: var(--s-8);
}
.review-form {
  margin-top: var(--s-10);
  max-width: 560px;
}
.review-form__head {
  display: flex;
  justify-content: space-between;
  align-items: baseline;
  gap: var(--s-2);
  margin-bottom: var(--s-4);
  flex-wrap: wrap;
}
.review-form__title {
  font-size: 18px;
  line-height: 26px;
  margin-bottom: 0;
}
.review-form__link {
  font-size: 13px;
  color: var(--c-muted);
  text-decoration: underline;
  text-underline-offset: 3px;
}
.review-form__link:hover {
  color: var(--c-ink);
}
.review-form--gestor {
  padding: var(--s-4);
  background: var(--c-sunken);
  border-radius: var(--r-md);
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

@media (max-width: 900px) {
  .pdp__layout,
  .reviews {
    grid-template-columns: 1fr;
    gap: var(--s-8);
  }
  .gallery {
    position: static;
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
    height: 64px;
    padding: 0 var(--gutter);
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
    font-size: 13px;
    font-weight: 500;
    text-overflow: ellipsis;
    white-space: nowrap;
  }
  .sticky-cta__price {
    font-size: 13px;
    color: var(--c-muted);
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
</style>
