<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { RouterLink } from 'vue-router'
import type { Product } from '@/types'
import { formatPrice } from '@/utils/format'
import { useMotion } from '@/composables/useMotion'
import ProductImage from '@/components/ProductImage.vue'

/**
 * Capa da loja: um varão com peças reais do catálogo (vêm da API, nunca do frontend).
 * As peças estão de perfil, como num charriot; a que tem o ponteiro ou o foco roda para
 * a frente e a legenda mostra nome e preço. Clicar (ou Enter) abre o detalhe.
 *
 * A abertura é só CSS (não espera pelo GSAP, não atrasa o LCP). O GSAP, quando chega,
 * acrescenta o balanço das peças com a velocidade do scroll e o parallax do título.
 */
const props = withDefaults(
  defineProps<{
    /** Produtos a pendurar; o varão usa no máximo `MAX_GARMENTS`. */
    products: Product[]
    loading?: boolean
  }>(),
  { loading: false },
)

const emit = defineEmits<{ select: [product: Product] }>()

const MAX_GARMENTS = 7

const garments = computed(() => props.products.slice(0, MAX_GARMENTS))
const active = ref(0)

// Começa ligeiramente fora do centro: a composição não é simétrica.
watch(
  garments,
  (list) => {
    active.value = Math.min(2, Math.max(0, list.length - 1))
  },
  { immediate: true },
)

const activeProduct = computed(() => garments.value[active.value] ?? null)

function hrefFor(product: Product): string {
  return `${import.meta.env.BASE_URL}products/${product.id}`
}

/* Em touch o primeiro toque só roda a peça; o segundo abre-a. Com rato o hover já a
   rodou e com teclado o foco também, por isso clicar/Enter navega logo. */
let navigatesOnClick = true

function onPointerDown(index: number, e: PointerEvent): void {
  navigatesOnClick = e.pointerType === 'mouse' || active.value === index
}

function onClick(index: number, e: MouseEvent): void {
  // Ctrl/Cmd/Shift + clique: o browser abre o href num separador novo.
  if (e.metaKey || e.ctrlKey || e.shiftKey) return
  e.preventDefault()
  const open = navigatesOnClick
  navigatesOnClick = true
  active.value = index
  const product = garments.value[index]
  if (open && product) emit('select', product)
}

/* ---------- Scroll: parallax do título + balanço das peças ---------- */
const root = ref<HTMLElement | null>(null)

useMotion(root, ({ gsap, ScrollTrigger }, el) => {
  const title = el.querySelector<HTMLElement>('.hero__title')
  const rail = el.querySelector<HTMLElement>('.rail')

  if (title) {
    gsap.to(title, {
      yPercent: -14,
      ease: 'none',
      scrollTrigger: { trigger: el, start: 'top top', end: 'bottom top', scrub: true },
    })
  }

  if (rail) {
    const clamp = gsap.utils.clamp(-8, 8)
    ScrollTrigger.create({
      trigger: rail,
      start: 'top bottom',
      end: 'bottom top',
      onUpdate(self) {
        // A inércia empurra as peças no sentido contrário ao scroll e depois acalma.
        gsap.to(rail, {
          '--sway': clamp(self.getVelocity() / -320),
          duration: 0.35,
          ease: 'power2.out',
          overwrite: true,
          onComplete: () => {
            gsap.to(rail, { '--sway': 0, duration: 1.6, ease: 'elastic.out(1, 0.3)' })
          },
        })
      },
    })
  }
})
</script>

<template>
  <section ref="root" class="hero" aria-labelledby="hero-title">
    <div class="container hero__head">
      <h1 id="hero-title" class="hero__title">
        <span class="hero__line" style="--l: 0"><span class="hero__line-inner">Confecionado</span></span>
        <span class="hero__line hero__line--end" style="--l: 1">
          <span class="hero__line-inner">em <em>Portugal</em></span>
        </span>
      </h1>
      <div class="hero__aside">
        <p class="hero__lede">Streetwear em algodão orgânico.</p>
        <RouterLink :to="{ name: 'products', hash: '#catalogo' }" class="hero__cta">
          Ver o catálogo
          <svg width="14" height="14" viewBox="0 0 14 14" aria-hidden="true">
            <path d="M7 1.5v11M2.5 8L7 12.5 11.5 8" fill="none" stroke="currentColor" stroke-width="1.4" />
          </svg>
        </RouterLink>
      </div>
    </div>

    <!-- Varão: skeleton enquanto carrega; sem produtos (vazio ou erro) a capa fica só com o título. -->
    <div v-if="loading || garments.length" class="rail" :aria-busy="loading">
      <div class="container rail__inner">
        <span class="rail__bar" aria-hidden="true" />

        <ul v-if="garments.length" class="rail__list" aria-label="Peças em destaque">
          <li
            v-for="(p, i) in garments"
            :key="p.id"
            class="rail__slot"
            :class="{ 'is-active': i === active }"
            :style="{ '--i': i }"
          >
            <a
              :href="hrefFor(p)"
              class="garment"
              data-cursor="Ver"
              :aria-label="`${p.name}, ${formatPrice(p.price)}`"
              :aria-current="i === active ? 'true' : undefined"
              @pointerenter="$event.pointerType === 'mouse' && (active = i)"
              @pointerdown="onPointerDown(i, $event)"
              @focus="active = i"
              @click="onClick(i, $event)"
            >
              <span class="garment__sway">
                <span class="garment__swing">
                  <span class="garment__turn">
                    <svg class="garment__hanger" viewBox="0 0 200 250" aria-hidden="true">
                      <path d="M100,44 L100,2 C100,-9 109,-11 112,-3" />
                      <path d="M42,64 Q72,46 100,44 Q128,46 158,64" />
                    </svg>
                    <span class="garment__plate">
                      <ProductImage :product="p" variant="thumb" />
                    </span>
                  </span>
                </span>
              </span>
            </a>
          </li>
        </ul>

        <ul v-else class="rail__list" aria-hidden="true">
          <li v-for="n in 5" :key="n" class="rail__slot rail__slot--sk" :style="{ '--i': n - 1 }">
            <span class="garment">
              <span class="garment__turn"><span class="skeleton garment__plate" /></span>
            </span>
          </li>
        </ul>
      </div>
    </div>

    <div v-if="activeProduct" class="container hero__caption">
      <Transition name="caption" mode="out-in">
        <div :key="activeProduct.id" class="caption">
          <p class="caption__name">{{ activeProduct.name }}</p>
          <p class="caption__meta">
            <span>{{ activeProduct.category_name }}</span>
            <span class="num">{{ formatPrice(activeProduct.price) }}</span>
          </p>
        </div>
      </Transition>
      <a
        :href="hrefFor(activeProduct)"
        class="hero__cta hero__cta--piece"
        @click.exact.prevent="emit('select', activeProduct)"
      >
        Ver peça
        <svg width="14" height="14" viewBox="0 0 14 14" aria-hidden="true">
          <path d="M1.5 7h11M8 2.5L12.5 7 8 11.5" fill="none" stroke="currentColor" stroke-width="1.4" />
        </svg>
      </a>
    </div>
  </section>
</template>

<style scoped>
.hero {
  --w: clamp(112px, 19vw, 320px); /* largura de uma peça de frente */
  position: relative;
  padding-top: clamp(24px, 4.5vw, 72px);
  overflow-x: clip;
}

/* ---------- Título ---------- */
.hero__head {
  position: relative;
}
.hero__title {
  font-family: var(--font-display);
  font-size: clamp(2.75rem, 12.4vw, 13.5rem);
  font-weight: 400;
  line-height: 0.9;
  letter-spacing: -0.035em;
  color: var(--c-ink);
}
.hero__title em {
  font-style: italic;
  color: var(--c-accent);
}
.hero__line {
  display: block;
  /* Máscara do reveal; o padding dá espaço aos descendentes e ao itálico. */
  overflow: hidden;
  padding: 0.04em 0.06em 0.16em 0;
  margin-bottom: -0.16em;
}
.hero__line--end {
  text-align: right;
}
.hero__line-inner {
  display: inline-block;
  animation: line-up var(--d-cine) var(--ease-out) both;
  animation-delay: calc(60ms + var(--l) * 120ms);
}
@keyframes line-up {
  from {
    transform: translateY(112%);
  }
}

.hero__aside {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: var(--s-3);
  margin-top: var(--s-8);
  animation: fade-up 900ms var(--ease-out) 420ms both;
}
.hero__lede {
  max-width: 22ch;
  font-size: var(--t-lead);
  line-height: 1.35;
  color: var(--c-ink-2);
}
.hero__cta {
  display: inline-flex;
  align-items: center;
  gap: var(--s-2);
  min-height: 44px;
  font-size: var(--t-label);
  font-weight: 600;
  letter-spacing: 0.14em;
  text-transform: uppercase;
  color: var(--c-ink);
  border-bottom: 1px solid currentColor;
}
.hero__cta svg {
  transition: transform var(--d-slow) var(--ease-out);
}
.hero__cta:hover svg {
  transform: translateY(3px);
}
.hero__cta--piece:hover svg {
  transform: translateX(4px);
}
@keyframes fade-up {
  from {
    opacity: 0;
    transform: translateY(16px);
  }
}
@media (min-width: 1100px) {
  /* O texto de apoio ocupa o vazio à esquerda da segunda linha (alinhada à direita). */
  .hero__aside {
    position: absolute;
    left: var(--gutter);
    bottom: 0.9vw;
    margin-top: 0;
  }
}

/* ---------- Varão ---------- */
.rail {
  --sway: 0;
  margin-top: clamp(28px, 4vw, 64px);
  background: var(--c-media);
}
.rail__inner {
  position: relative;
  padding-top: calc(var(--w) * 0.16);
  padding-bottom: calc(var(--w) * 0.14);
}
.rail__bar {
  position: absolute;
  top: calc(var(--w) * 0.16);
  left: 0;
  right: 0;
  height: 3px;
  background: var(--c-night);
  transform-origin: left;
  animation: bar-draw 1300ms var(--ease-out) 160ms both;
}
@keyframes bar-draw {
  from {
    transform: scaleX(0);
  }
}
.rail__list {
  position: relative;
  display: flex;
  justify-content: space-between;
  list-style: none;
  height: calc(var(--w) * 1.31);
}
.rail__slot {
  position: relative;
  flex: 0 0 calc(var(--w) * 0.4);
  height: 100%;
  transform-origin: 50% 0;
  transition: flex-basis 900ms var(--ease-out);
  /* A peça entra a deslizar pelo varão e ainda balança ao parar. */
  animation: slot-in 1500ms var(--ease-out) both;
  animation-delay: calc(360ms + var(--i) * 90ms);
}
.rail__slot.is-active {
  flex-basis: var(--w);
  z-index: 2;
}
@keyframes slot-in {
  0% {
    opacity: 0;
    transform: translateX(46vw) rotate(-12deg);
  }
  20% {
    opacity: 1;
  }
  58% {
    transform: translateX(0) rotate(5deg);
  }
  78% {
    transform: translateX(0) rotate(-2deg);
  }
  100% {
    transform: none;
  }
}

/* O alvo de clique é o slot inteiro (≥ 44 px); a peça desenha-se para fora dele. */
.garment {
  position: absolute;
  inset: 0;
  display: block;
  color: inherit;
}
.garment:focus-visible {
  outline: 2px solid var(--c-night);
  outline-offset: 4px;
}
.garment__sway,
.garment__swing,
.garment__turn {
  position: absolute;
  top: 0;
  left: 50%;
  width: var(--w);
  height: 100%;
  margin-left: calc(var(--w) / -2);
  pointer-events: none;
}
.garment__swing,
.garment__turn {
  left: 0;
  margin-left: 0;
}
.garment__sway {
  transform-origin: 50% 0;
  /* Cada peça balança um pouco diferente das vizinhas. */
  transform: rotate(calc(var(--sway) * (0.7 + var(--i) * 0.09) * 1deg));
}
.garment__swing {
  transform-origin: 50% 0;
}
.is-active .garment__swing {
  animation: nudge 1200ms var(--ease-out);
}
@keyframes nudge {
  0% {
    transform: rotate(0deg);
  }
  22% {
    transform: rotate(4deg);
  }
  52% {
    transform: rotate(-2deg);
  }
  78% {
    transform: rotate(0.8deg);
  }
  100% {
    transform: rotate(0deg);
  }
}
.garment__turn {
  transform: perspective(900px) rotateY(-66deg) scale(0.94);
  transition: transform 950ms var(--ease-swing);
}
.is-active .garment__turn {
  transform: perspective(900px) rotateY(0deg) scale(1);
}
.garment__hanger {
  position: absolute;
  top: calc(var(--w) * 0.06);
  left: 0;
  width: 100%;
  height: calc(var(--w) * 1.25);
  overflow: visible;
  fill: none;
  stroke: var(--c-night);
  stroke-width: 3.2;
  stroke-linecap: round;
}
.garment__plate {
  position: absolute;
  top: calc(var(--w) * 0.06);
  left: 0;
  display: grid;
  place-items: center;
  width: 100%;
  height: calc(var(--w) * 1.25);
  filter: drop-shadow(0 calc(var(--w) * 0.07) calc(var(--w) * 0.06) var(--c-shadow));
}
.rail__slot--sk {
  animation: none;
}
.rail__slot--sk .garment__plate {
  filter: none;
}
.rail__slot--sk .garment__turn {
  transition: none;
}

/* ---------- Legenda da peça ativa ---------- */
.hero__caption {
  display: flex;
  align-items: flex-end;
  justify-content: space-between;
  gap: var(--s-6);
  padding-top: var(--s-5);
  min-height: 96px;
}
.caption__name {
  font-family: var(--font-display);
  font-size: var(--t-h2);
  line-height: 1.05;
  letter-spacing: -0.02em;
  text-wrap: balance;
}
.caption__meta {
  display: flex;
  gap: var(--s-4);
  margin-top: var(--s-2);
  font-size: var(--t-small);
  color: var(--c-muted);
}
.caption-enter-active,
.caption-leave-active {
  transition:
    opacity var(--d-base) var(--ease-std),
    transform var(--d-base) var(--ease-std);
}
.caption-enter-from {
  opacity: 0;
  transform: translateY(8px);
}
.caption-leave-to {
  opacity: 0;
}

@media (max-width: 640px) {
  /* Cinco peças cabem em 375 px sem scroll horizontal. */
  .rail__slot:nth-child(n + 6) {
    display: none;
  }
  .hero__caption {
    flex-direction: column;
    align-items: flex-start;
    gap: var(--s-2);
  }
}

@media (prefers-reduced-motion: reduce) {
  .hero__line-inner,
  .hero__aside,
  .rail__bar,
  .rail__slot,
  .is-active .garment__swing {
    animation: none;
  }
  .rail__slot,
  .garment__turn {
    transition: none;
  }
}
</style>
