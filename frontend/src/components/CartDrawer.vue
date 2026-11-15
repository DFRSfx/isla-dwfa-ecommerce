<script setup lang="ts">
import { computed, ref, toRef, useId, watch } from 'vue'
import { RouterLink, useRoute, useRouter } from 'vue-router'
import { useCartStore, FREE_SHIPPING_THRESHOLD, MAX_LINE_QTY } from '@/stores/cart'
import { useOverlay } from '@/composables/useOverlay'
import { useConfirmRemove } from '@/composables/useBagActions'
import { formatPrice, fromCents, toCents } from '@/utils/format'
import ProductImage from '@/components/ProductImage.vue'
import QuantityStepper from '@/components/QuantityStepper.vue'
import RemoveItemDialog from '@/components/RemoveItemDialog.vue'

const cart = useCartStore()
const removal = useConfirmRemove()
const route = useRoute()
const router = useRouter()

const panel = ref<HTMLElement | null>(null)
const closeBtn = ref<HTMLElement | null>(null)
const titleId = `cart-title-${useId()}`

useOverlay(toRef(cart, 'isOpen'), {
  onClose: () => cart.close(),
  container: panel,
  initialFocus: closeBtn,
})

watch(
  () => route.fullPath,
  () => cart.close(),
)

const progressPercent = computed(() => Math.round(cart.freeShippingProgress * 100))

function lineTotal(price: string, qty: number): string {
  return formatPrice(fromCents(toCents(price) * qty))
}

function checkout(): void {
  cart.close()
  void router.push({ name: 'new-order' })
}

function explore(): void {
  cart.close()
  if (route.name !== 'products') void router.push({ name: 'products' })
}
</script>

<template>
  <Teleport to="body">
    <Transition name="drawer">
      <div v-if="cart.isOpen" class="drawer">
        <div class="drawer__scrim" aria-hidden="true" @click="cart.close()" />
        <aside
          ref="panel"
          class="drawer__panel"
          role="dialog"
          aria-modal="true"
          :aria-labelledby="titleId"
          tabindex="-1"
        >
          <header class="drawer__header">
            <h2 :id="titleId" class="drawer__title">
              Saco <span class="num drawer__count">({{ cart.totalItemsCount }})</span>
            </h2>
            <button
              ref="closeBtn"
              type="button"
              class="icon-btn"
              aria-label="Fechar saco"
              @click="cart.close()"
            >
              <svg width="16" height="16" viewBox="0 0 16 16" aria-hidden="true">
                <path d="M3 3l10 10M13 3L3 13" stroke="currentColor" stroke-width="1.5" />
              </svg>
            </button>
          </header>

          <template v-if="!cart.isEmpty">
            <div class="shipping">
              <p v-if="cart.hasFreeShipping" class="shipping__text shipping__text--done">
                <svg width="14" height="14" viewBox="0 0 14 14" aria-hidden="true">
                  <path d="M2.5 7.5l3 3 6-7" fill="none" stroke="currentColor" stroke-width="1.6" />
                </svg>
                Tens envio gratuito
              </p>
              <p v-else class="shipping__text">
                Faltam <strong class="num">{{ formatPrice(cart.remainingForFreeShipping) }}</strong>
                para teres envio gratuito
              </p>
              <div
                class="shipping__track"
                role="progressbar"
                aria-label="Progresso para envio gratuito"
                aria-valuemin="0"
                aria-valuemax="100"
                :aria-valuenow="progressPercent"
                :aria-valuetext="`${formatPrice(cart.subtotalPrice)} de ${formatPrice(FREE_SHIPPING_THRESHOLD)}`"
              >
                <span
                  class="shipping__fill"
                  :class="{ 'is-done': cart.hasFreeShipping }"
                  :style="{ transform: `scaleX(${cart.freeShippingProgress})` }"
                />
              </div>
            </div>

            <div class="drawer__body" data-lenis-prevent>
              <TransitionGroup tag="ul" name="line" class="lines">
                <li
                  v-for="(item, index) in cart.items"
                  :key="`${item.product.id}-${item.size}`"
                  class="line"
                >
                  <div class="line__thumb">
                    <ProductImage :product="item.product" variant="thumb" />
                  </div>
                  <div class="line__info">
                    <div class="line__top">
                      <RouterLink
                        :to="{ name: 'product', params: { id: String(item.product.id) } }"
                        class="line__name"
                        :title="item.product.name"
                      >
                        {{ item.product.name }}
                      </RouterLink>
                      <span class="line__total num">{{ lineTotal(item.product.price, item.quantity) }}</span>
                    </div>
                    <p class="line__meta">
                      Tamanho {{ item.size }}
                      <span v-if="item.product.sku" class="mono line__sku">{{ item.product.sku }}</span>
                    </p>
                    <div class="line__actions">
                      <QuantityStepper
                        size="sm"
                        :model-value="item.quantity"
                        :max="Math.min(item.product.stock, MAX_LINE_QTY)"
                        :label="`Quantidade de ${item.product.name}`"
                        @update:model-value="cart.updateQuantity(index, $event)"
                      />
                      <button
                        type="button"
                        class="line__remove"
                        :aria-label="`Remover ${item.product.name}, tamanho ${item.size}`"
                        @click="removal.ask(index)"
                      >
                        Remover
                      </button>
                    </div>
                  </div>
                </li>
              </TransitionGroup>
            </div>

            <footer class="drawer__footer">
              <div class="summary">
                <span>Subtotal</span>
                <strong class="num">{{ formatPrice(cart.subtotalPrice) }}</strong>
              </div>
              <p class="summary__note">Portes e descontos calculados no checkout.</p>
              <button type="button" class="btn btn--primary btn--lg btn--block" @click="checkout">
                Finalizar encomenda
                <svg width="14" height="14" viewBox="0 0 14 14" aria-hidden="true">
                  <path d="M1.5 7h11M8 2.5L12.5 7 8 11.5" fill="none" stroke="currentColor" stroke-width="1.4" />
                </svg>
              </button>
              <button type="button" class="text-btn drawer__continue" @click="cart.close()">
                Continuar a comprar
              </button>
            </footer>
          </template>

          <div v-else class="empty">
            <svg width="40" height="40" viewBox="0 0 40 40" aria-hidden="true" class="empty__icon">
              <path
                d="M8 14h24l-2 20H10L8 14zM14 14v-3a6 6 0 0 1 12 0v3"
                fill="none"
                stroke="currentColor"
                stroke-width="1.5"
              />
            </svg>
            <h3>O teu saco está vazio</h3>
            <p>Descobre a coleção e adiciona as tuas peças.</p>
            <button type="button" class="btn btn--secondary" @click="explore">Explorar catálogo</button>
          </div>
        </aside>
      </div>
    </Transition>
  </Teleport>

  <RemoveItemDialog
    :item="removal.pending.value"
    @confirm="removal.confirm"
    @cancel="removal.cancel"
  />
</template>

<style scoped>
.drawer {
  position: fixed;
  inset: 0;
  z-index: 50;
}
.drawer__scrim {
  position: absolute;
  inset: 0;
  background: var(--c-scrim);
}
.drawer__panel {
  position: absolute;
  top: 0;
  right: 0;
  bottom: 0;
  width: min(480px, 100vw);
  display: grid;
  grid-template-rows: auto auto 1fr auto;
  background: var(--c-surface);
  box-shadow: var(--e-overlay);
}
.drawer__panel:focus {
  outline: none;
}
.drawer__header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  height: var(--header-h);
  padding: 0 var(--s-3) 0 var(--s-6);
  border-bottom: 1px solid var(--c-border);
}
.drawer__title {
  font-family: var(--font-display);
  font-size: 1.75rem;
  line-height: 1.1;
  font-weight: 400;
  letter-spacing: -0.02em;
}
.drawer__count {
  font-family: var(--font-sans);
  font-size: var(--t-small);
  letter-spacing: 0;
  color: var(--c-muted);
  font-weight: 500;
}

/* Free shipping */
.shipping {
  padding: var(--s-4) var(--s-6);
  border-bottom: 1px solid var(--c-border);
}
.shipping__text {
  display: flex;
  align-items: center;
  gap: var(--s-2);
  margin-bottom: var(--s-3);
  font-size: 13px;
  line-height: 20px;
  color: var(--c-ink-2);
}
.shipping__text strong {
  color: var(--c-ink);
}
.shipping__text--done {
  color: var(--c-positive);
  font-weight: 500;
}
.shipping__track {
  height: 2px;
  background: var(--c-border);
  overflow: hidden;
}
.shipping__fill {
  display: block;
  height: 100%;
  background: var(--c-ink);
  transform-origin: left;
  transition:
    transform var(--d-slow) var(--ease-out),
    background-color var(--d-base) var(--ease-std);
}
.shipping__fill.is-done {
  background: var(--c-positive);
}

/* Lines */
.drawer__body {
  overflow-y: auto;
  overscroll-behavior: contain;
  padding: 0 var(--s-6);
}
.lines {
  list-style: none;
  position: relative;
}
.line {
  display: grid;
  grid-template-columns: 72px 1fr;
  gap: var(--s-4);
  padding: var(--s-5) 0;
  border-bottom: 1px solid var(--c-border);
}
.line:last-child {
  border-bottom: none;
}
.line__thumb {
  display: grid;
  place-items: center;
  width: 72px;
  height: 90px;
  padding: var(--s-2);
  overflow: hidden;
  background: var(--c-media);
}
.line__thumb:has(.product-image) {
  padding: 0;
}
.line__info {
  display: flex;
  flex-direction: column;
  gap: var(--s-1);
  min-width: 0;
}
.line__top {
  display: flex;
  justify-content: space-between;
  gap: var(--s-3);
}
.line__name {
  overflow: hidden;
  font-size: 14px;
  font-weight: 500;
  line-height: 20px;
  color: var(--c-ink);
  text-overflow: ellipsis;
  white-space: nowrap;
}
.line__name:hover {
  text-decoration: underline;
  text-underline-offset: 3px;
}
.line__total {
  flex-shrink: 0;
  font-size: 14px;
  font-weight: 600;
}
.line__meta {
  display: flex;
  align-items: center;
  gap: var(--s-2);
  font-size: 13px;
  line-height: 20px;
  color: var(--c-muted);
}
.line__sku {
  color: var(--c-muted);
}
.line__actions {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-top: var(--s-2);
}
.line__remove {
  min-height: 44px;
  padding: var(--s-2) 0;
  border: none;
  background: none;
  font: inherit;
  font-size: 13px;
  color: var(--c-muted);
  text-decoration: underline;
  text-underline-offset: 3px;
  cursor: pointer;
  transition: color var(--d-fast) var(--ease-std);
}
.line__remove:hover {
  color: var(--c-negative);
}

/* Footer */
.drawer__footer {
  display: flex;
  flex-direction: column;
  gap: var(--s-3);
  padding: var(--s-5) var(--s-6) var(--s-6);
  border-top: 1px solid var(--c-border);
}
.summary {
  display: flex;
  justify-content: space-between;
  font-size: 15px;
}
.summary strong {
  font-weight: 600;
}
.summary__note {
  margin-top: calc(var(--s-2) * -1);
  font-size: 13px;
  color: var(--c-muted);
}
.drawer__continue {
  align-self: center;
}

/* Empty */
.empty {
  grid-row: 2 / -1;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: var(--s-3);
  padding: var(--s-8);
  text-align: center;
}
.empty__icon {
  color: var(--c-muted);
  margin-bottom: var(--s-2);
}
.empty h3 {
  font-family: var(--font-display);
  font-size: var(--t-h2);
  font-weight: 400;
  line-height: 1.05;
  letter-spacing: -0.02em;
}
.empty p {
  font-size: 13px;
  color: var(--c-muted);
  margin-bottom: var(--s-3);
}

/* Drawer transitions */
.drawer-enter-active,
.drawer-leave-active {
  transition: opacity var(--d-slow);
}
.drawer-enter-active .drawer__scrim {
  transition: opacity var(--d-base) var(--ease-std);
}
.drawer-enter-active .drawer__panel {
  transition: transform var(--d-slow) var(--ease-out);
}
.drawer-leave-active .drawer__scrim,
.drawer-leave-active .drawer__panel {
  transition:
    opacity var(--d-exit) var(--ease-in),
    transform var(--d-exit) var(--ease-in);
}
.drawer-enter-from .drawer__scrim,
.drawer-leave-to .drawer__scrim {
  opacity: 0;
}
.drawer-enter-from .drawer__panel,
.drawer-leave-to .drawer__panel {
  transform: translateX(100%);
}

/* Line add/remove */
.line-enter-active,
.line-leave-active {
  transition:
    opacity var(--d-base) var(--ease-std),
    transform var(--d-base) var(--ease-std);
}
.line-enter-from,
.line-leave-to {
  opacity: 0;
  transform: translateX(16px);
}
.line-leave-active {
  position: absolute;
  width: 100%;
}
.line-move {
  transition: transform var(--d-base) var(--ease-std);
}
</style>
