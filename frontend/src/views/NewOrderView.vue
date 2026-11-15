<script setup lang="ts">
import { computed, nextTick, onMounted, reactive, ref } from 'vue'
import { RouterLink, useRouter } from 'vue-router'
import { post, ApiError } from '@/api/client'
import { useCartStore, MAX_LINE_QTY, type StockAdjustment } from '@/stores/cart'
import { useConfirmRemove } from '@/composables/useBagActions'
import { formatPrice, fromCents, toCents } from '@/utils/format'
import ProductImage from '@/components/ProductImage.vue'
import QuantityStepper from '@/components/QuantityStepper.vue'
import RemoveItemDialog from '@/components/RemoveItemDialog.vue'
import CompleteYourOrder from '@/components/CompleteYourOrder.vue'

const router = useRouter()
const cart = useCartStore()
/* ---------- Remove with confirmation ---------- */
const removal = useConfirmRemove()

/* ---------- Recommendations ---------- */
const bagProductIds = computed(() => cart.items.map((i) => i.product.id))
const bagCategories = computed(() => [
  ...new Set(cart.items.flatMap((i) => (i.product.category === undefined ? [] : [i.product.category]))),
])

/* ---------- Stock refresh on entry ---------- */
const refreshing = ref(!cart.isEmpty)
const adjustments = ref<StockAdjustment[]>([])

onMounted(async () => {
  if (cart.isEmpty) return
  try {
    adjustments.value = await cart.refreshStock()
  } finally {
    refreshing.value = false
  }
})

/* ---------- Shipping form ---------- */
type FieldKey = 'address' | 'postal' | 'city' | 'phone'

const form = reactive<Record<FieldKey, string>>({ address: '', postal: '', city: '', phone: '' })
const errors = reactive<Partial<Record<FieldKey, string>>>({})
const touched = reactive<Partial<Record<FieldKey, boolean>>>({})

const POSTAL_RE = /^\d{4}-\d{3}$/
const PHONE_RE = /^[29]\d{8}$/

function validate(key: FieldKey): boolean {
  const value = form[key].trim()
  let message: string | undefined
  if (!value) {
    message = {
      address: 'Indica a morada de entrega.',
      postal: 'Indica o código postal.',
      city: 'Indica a cidade.',
      phone: 'Indica um contacto telefónico.',
    }[key]
  } else if (key === 'postal' && !POSTAL_RE.test(value)) {
    message = 'Formato 0000-000.'
  } else if (key === 'phone' && !PHONE_RE.test(value.replace(/\s/g, ''))) {
    message = 'Número com 9 dígitos, a começar por 9 ou 2.'
  }
  if (message) errors[key] = message
  else delete errors[key]
  return !message
}

function onBlur(key: FieldKey): void {
  touched[key] = true
  validate(key)
}

function formatPostal(): void {
  const digits = form.postal.replace(/\D/g, '').slice(0, 7)
  form.postal = digits.length > 4 ? `${digits.slice(0, 4)}-${digits.slice(4)}` : digits
}

const FIELD_ORDER: FieldKey[] = ['address', 'postal', 'city', 'phone']

/* D2/D3: the API has one address field, so contact details and sizes travel inside it. */
function shippingAddress(): string {
  const sizes = cart.items.map((i) => `${i.product.name} (${i.size}) ×${i.quantity}`).join('; ')
  return (
    `${form.address.trim()}, ${form.postal.trim()} ${form.city.trim()} · Tel: ${form.phone.replace(/\s/g, '')}` +
    `\nTamanhos: ${sizes}`
  )
}

/** The API rejects repeated products, so sizes of the same product are merged. */
function orderItems(): { product: number; quantity: number }[] {
  const byProduct = new Map<number, number>()
  for (const item of cart.items) {
    byProduct.set(item.product.id, (byProduct.get(item.product.id) ?? 0) + item.quantity)
  }
  return [...byProduct].map(([product, quantity]) => ({ product, quantity }))
}

/* ---------- Coupon ---------- */
interface CouponResponse {
  valid: boolean
  id: number
  code: string
  discount_percent: number
}

const couponCode = ref('')
const couponValidating = ref(false)
const appliedCoupon = ref<CouponResponse | null>(null)
const couponError = ref<string | null>(null)
const couponInput = ref<HTMLInputElement | null>(null)

function problemMessage(e: ApiError, keys: string[], fallback: string): string {
  for (const key of keys) {
    const v = e.problem?.[key]
    if (Array.isArray(v) && v.length) return String(v[0])
    if (typeof v === 'string' && v) return v
  }
  return e.message || fallback
}

async function applyCoupon(): Promise<void> {
  const code = couponCode.value.trim().toUpperCase()
  if (!code || couponValidating.value) return
  couponError.value = null
  couponValidating.value = true
  try {
    const res = await post<CouponResponse>('/api/v1/coupons/validate/', { code })
    appliedCoupon.value = res
  } catch (e) {
    appliedCoupon.value = null
    couponError.value =
      e instanceof ApiError
        ? problemMessage(e, ['code', 'detail'], 'Cupão inválido.')
        : 'Sem ligação ao servidor.'
    await nextTick()
    couponInput.value?.focus()
  } finally {
    couponValidating.value = false
  }
}

function removeCoupon(): void {
  appliedCoupon.value = null
  couponCode.value = ''
  couponError.value = null
}

/* ---------- Totals (cents) ---------- */
const subtotalCents = computed(() => toCents(cart.subtotalPrice))
const discountCents = computed(() =>
  appliedCoupon.value ? Math.round((subtotalCents.value * appliedCoupon.value.discount_percent) / 100) : 0,
)
const shippingCents = computed(() => toCents(cart.shippingCost))
const totalCents = computed(() =>
  Math.max(0, subtotalCents.value - discountCents.value + shippingCents.value),
)

function lineTotal(price: string, qty: number): string {
  return formatPrice(fromCents(toCents(price) * qty))
}

/* ---------- Per-line errors from the API (400 on items[i].quantity) ---------- */
/** Keyed by product id: the API sees one line per product, the bag one per size. */
const itemErrors = ref<Record<number, string>>({})

function firstMessage(value: unknown): string | null {
  if (Array.isArray(value) && value.length) return String(value[0])
  if (typeof value === 'string' && value) return value
  return null
}

/**
 * Maps item errors back to the products that were sent, by position. DRF sends
 * `items: { "1": { quantity: [...] } }` (only failing positions); a list
 * (`[{}, { quantity: [...] }]`) is accepted too.
 */
function collectItemErrors(sent: { product: number }[], problemItems: unknown): Record<number, string> {
  const found: Record<number, string> = {}
  if (typeof problemItems !== 'object' || problemItems === null) return found
  Object.entries(problemItems).forEach(([position, entry]: [string, unknown]) => {
    const productId = sent[Number(position)]?.product
    if (productId === undefined || typeof entry !== 'object' || entry === null) return
    const fields = entry as Record<string, unknown>
    const message = firstMessage(fields.quantity) ?? firstMessage(fields.product)
    if (message) found[productId] = message
  })
  return found
}

function onQuantityChange(index: number, quantity: number): void {
  const productId = cart.items[index]?.product.id
  cart.updateQuantity(index, quantity)
  if (productId !== undefined) delete itemErrors.value[productId]
}

/* ---------- Submit ---------- */
const submitting = ref(false)
const generalError = ref<string | null>(null)
const summaryOpen = ref(false)

async function submitOrder(): Promise<void> {
  if (submitting.value) return
  generalError.value = null

  const invalid = FIELD_ORDER.filter((k) => {
    touched[k] = true
    return !validate(k)
  })
  if (invalid.length) {
    document.getElementById(`co-${invalid[0]}`)?.focus()
    return
  }
  if (cart.isEmpty) return

  submitting.value = true
  itemErrors.value = {}
  const items = orderItems()
  try {
    await post('/api/v1/orders/', {
      shipping_address: shippingAddress(),
      items,
      coupon: appliedCoupon.value?.id,
    })
    cart.clearCart()
    void router.push({ name: 'orders' })
  } catch (e) {
    if (e instanceof ApiError) {
      const p = e.problem
      if (p?.shipping_address) {
        errors.address = problemMessage(e, ['shipping_address'], 'Morada inválida.')
      }
      if (p?.coupon) {
        appliedCoupon.value = null
        couponError.value = problemMessage(e, ['coupon'], 'Cupão inválido.')
      }
      itemErrors.value = collectItemErrors(items, p?.items)
      generalError.value = p?.items
        ? 'Alguns artigos já não têm stock suficiente. Revê as quantidades.'
        : (p?.detail ?? p?.title ?? e.message ?? 'Não foi possível criar a encomenda.')
    } else {
      generalError.value = 'Sem ligação ao servidor. Tenta novamente.'
    }
  } finally {
    submitting.value = false
  }
}
</script>

<template>
  <div class="checkout container">
    <header class="checkout__head">
      <RouterLink :to="{ name: 'products' }" class="back">
        <svg width="14" height="14" viewBox="0 0 14 14" aria-hidden="true">
          <path d="M12.5 7h-11M6 2.5L1.5 7 6 11.5" fill="none" stroke="currentColor" stroke-width="1.4" />
        </svg>
        Continuar a comprar
      </RouterLink>
      <h1 class="checkout__title">Finalizar encomenda</h1>
    </header>

    <!-- Empty -->
    <div v-if="cart.isEmpty && !refreshing" class="state-block">
      <h3>O teu saco está vazio</h3>
      <p>Adiciona peças ao saco para finalizares a encomenda.</p>
      <RouterLink :to="{ name: 'products' }" class="btn btn--secondary">Explorar catálogo</RouterLink>
    </div>

    <!-- Skeleton while stock is re-checked -->
    <div v-else-if="refreshing" class="checkout__grid" aria-busy="true">
      <div class="sk-col" aria-hidden="true">
        <div v-for="n in 4" :key="n" class="skeleton" style="height: 44px" />
        <div v-for="n in 2" :key="`r${n}`" class="skeleton" style="height: 80px" />
      </div>
      <div class="sk-card" aria-hidden="true">
        <div v-for="n in 5" :key="n" class="skeleton" style="height: 16px" />
        <div class="skeleton" style="height: 52px" />
      </div>
    </div>

    <form v-else class="checkout__grid" novalidate @submit.prevent="submitOrder">
      <div class="checkout__main">
        <p v-if="generalError" class="banner banner--error" role="alert">{{ generalError }}</p>
        <div v-if="adjustments.length" class="banner banner--info" role="status">
          <p>Atualizámos o teu saco de acordo com o stock disponível:</p>
          <ul>
            <li v-for="a in adjustments" :key="`${a.name}-${a.size}`">
              {{ a.name }} ({{ a.size }}): {{ a.to === 0 ? 'esgotado, removido' : `${a.from} → ${a.to}` }}
            </li>
          </ul>
        </div>

        <fieldset class="section">
          <legend class="section__title">Contacto e entrega</legend>
          <div class="field">
            <label for="co-address" class="field__label">Morada</label>
            <input
              id="co-address"
              v-model="form.address"
              type="text"
              class="input"
              autocomplete="street-address"
              placeholder="Rua, número, andar"
              :aria-invalid="errors.address ? 'true' : 'false'"
              :aria-describedby="errors.address ? 'co-address-err' : undefined"
              @blur="onBlur('address')"
            />
            <span v-if="errors.address" id="co-address-err" class="field__error">{{ errors.address }}</span>
          </div>
          <div class="row">
            <div class="field">
              <label for="co-postal" class="field__label">Código postal</label>
              <input
                id="co-postal"
                v-model="form.postal"
                type="text"
                class="input num"
                inputmode="numeric"
                autocomplete="postal-code"
                placeholder="4000-123"
                maxlength="8"
                :aria-invalid="errors.postal ? 'true' : 'false'"
                :aria-describedby="errors.postal ? 'co-postal-err' : undefined"
                @input="formatPostal"
                @blur="onBlur('postal')"
              />
              <span v-if="errors.postal" id="co-postal-err" class="field__error">{{ errors.postal }}</span>
            </div>
            <div class="field">
              <label for="co-city" class="field__label">Cidade</label>
              <input
                id="co-city"
                v-model="form.city"
                type="text"
                class="input"
                autocomplete="address-level2"
                :aria-invalid="errors.city ? 'true' : 'false'"
                :aria-describedby="errors.city ? 'co-city-err' : undefined"
                @blur="onBlur('city')"
              />
              <span v-if="errors.city" id="co-city-err" class="field__error">{{ errors.city }}</span>
            </div>
          </div>
          <div class="field">
            <label for="co-phone" class="field__label">Telemóvel</label>
            <input
              id="co-phone"
              v-model="form.phone"
              type="tel"
              class="input num"
              inputmode="tel"
              autocomplete="tel-national"
              placeholder="912 345 678"
              :aria-invalid="errors.phone ? 'true' : 'false'"
              :aria-describedby="errors.phone ? 'co-phone-err' : undefined"
              @blur="onBlur('phone')"
            />
            <span v-if="errors.phone" id="co-phone-err" class="field__error">{{ errors.phone }}</span>
          </div>
        </fieldset>

        <section class="section" aria-labelledby="co-items">
          <h2 id="co-items" class="section__title">
            Artigos <span class="num muted">({{ cart.totalItemsCount }})</span>
          </h2>
          <ul class="items">
            <li v-for="(item, index) in cart.items" :key="`${item.product.id}-${item.size}`" class="item">
              <div class="item__thumb"><ProductImage :product="item.product" variant="thumb" /></div>
              <div class="item__info">
                <p class="item__name">{{ item.product.name }}</p>
                <p class="item__meta">
                  Tamanho {{ item.size }}
                  <span v-if="item.product.sku" class="mono">· {{ item.product.sku }}</span>
                </p>
                <QuantityStepper
                  size="sm"
                  :model-value="item.quantity"
                  :max="Math.min(item.product.stock, MAX_LINE_QTY)"
                  :label="`Quantidade de ${item.product.name}`"
                  :aria-invalid="itemErrors[item.product.id] ? 'true' : undefined"
                  :aria-describedby="itemErrors[item.product.id] ? `co-item-${index}-err` : undefined"
                  @update:model-value="onQuantityChange(index, $event)"
                />
                <span
                  v-if="itemErrors[item.product.id]"
                  :id="`co-item-${index}-err`"
                  class="field__error"
                  role="alert"
                >
                  {{ itemErrors[item.product.id] }}
                </span>
              </div>
              <div class="item__end">
                <span class="num item__total">{{ lineTotal(item.product.price, item.quantity) }}</span>
                <button
                  type="button"
                  class="icon-btn"
                  :aria-label="`Remover ${item.product.name}, tamanho ${item.size}`"
                  @click="removal.ask(index)"
                >
                  <svg width="14" height="14" viewBox="0 0 14 14" aria-hidden="true">
                    <path d="M3 3l8 8M11 3l-8 8" stroke="currentColor" stroke-width="1.5" />
                  </svg>
                </button>
              </div>
            </li>
          </ul>
        </section>
      </div>

      <aside class="summary" aria-labelledby="co-summary">
        <button
          type="button"
          class="summary__toggle"
          :aria-expanded="summaryOpen"
          aria-controls="co-summary-body"
          @click="summaryOpen = !summaryOpen"
        >
          <span>Resumo da encomenda</span>
          <strong class="num">{{ formatPrice(fromCents(totalCents)) }}</strong>
        </button>

        <div id="co-summary-body" class="summary__body" :class="{ 'is-open': summaryOpen }">
          <h2 id="co-summary" class="summary__title">Resumo</h2>

          <ul class="mini">
            <li v-for="item in cart.items" :key="`${item.product.id}-${item.size}`">
              <span class="mini__name">{{ item.product.name }} <span class="muted">×{{ item.quantity }}</span></span>
              <span class="num">{{ lineTotal(item.product.price, item.quantity) }}</span>
            </li>
          </ul>

          <div class="coupon">
            <div v-if="appliedCoupon" class="coupon__applied">
              <span>
                <span class="mono">{{ appliedCoupon.code }}</span> · −{{ appliedCoupon.discount_percent }}%
              </span>
              <button type="button" class="text-btn" @click="removeCoupon">Remover</button>
            </div>
            <template v-else>
              <label for="co-coupon" class="field__label">Cupão de desconto</label>
              <div class="coupon__row">
                <input
                  id="co-coupon"
                  ref="couponInput"
                  v-model="couponCode"
                  type="text"
                  class="input coupon__input"
                  placeholder="BEMVINDO10"
                  autocomplete="off"
                  :disabled="couponValidating"
                  :aria-invalid="couponError ? 'true' : 'false'"
                  :aria-describedby="couponError ? 'co-coupon-err' : undefined"
                  @keydown.enter.prevent="applyCoupon"
                />
                <button
                  type="button"
                  class="btn btn--ghost"
                  :disabled="!couponCode.trim() || couponValidating"
                  :aria-busy="couponValidating"
                  @click="applyCoupon"
                >
                  <span v-if="couponValidating" class="spinner" aria-hidden="true" />
                  {{ couponValidating ? 'A validar' : 'Aplicar' }}
                </button>
              </div>
              <span v-if="couponError" id="co-coupon-err" class="field__error" role="alert">{{ couponError }}</span>
            </template>
          </div>

          <dl class="totals num">
            <div class="totals__row">
              <dt>Subtotal</dt>
              <dd>{{ formatPrice(fromCents(subtotalCents)) }}</dd>
            </div>
            <div class="totals__row">
              <dt>Envio</dt>
              <dd :class="{ 'is-free': shippingCents === 0 }">
                {{ shippingCents === 0 ? 'Gratuito' : formatPrice(fromCents(shippingCents)) }}
              </dd>
            </div>
            <div v-if="appliedCoupon" class="totals__row totals__row--discount">
              <dt>Cupão {{ appliedCoupon.code }} (−{{ appliedCoupon.discount_percent }}%)</dt>
              <dd>−{{ formatPrice(fromCents(discountCents)) }}</dd>
            </div>
            <div class="totals__row totals__row--total">
              <dt>Total</dt>
              <dd>{{ formatPrice(fromCents(totalCents)) }}</dd>
            </div>
          </dl>

          <p class="disclaimer">
            O total final é confirmado pelo servidor. Portes apresentados a título informativo.
          </p>

          <button
            type="submit"
            class="btn btn--primary btn--lg btn--block"
            :disabled="submitting || cart.isEmpty"
            :aria-busy="submitting"
          >
            <template v-if="submitting">
              <span class="spinner spinner--light" aria-hidden="true" /> A processar encomenda…
            </template>
            <template v-else>Confirmar encomenda · {{ formatPrice(fromCents(totalCents)) }}</template>
          </button>
        </div>
      </aside>
    </form>

    <CompleteYourOrder
      v-if="!refreshing"
      :exclude-ids="bagProductIds"
      :prefer-categories="bagCategories"
    />

    <RemoveItemDialog
      :item="removal.pending.value"
      @confirm="removal.confirm"
      @cancel="removal.cancel"
    />
  </div>
</template>

<style scoped>
.checkout {
  padding-top: var(--s-8);
}
.checkout__head {
  margin-bottom: var(--s-8);
}
.back {
  display: inline-flex;
  align-items: center;
  gap: var(--s-2);
  min-height: 44px;
  font-size: var(--t-caption);
  color: var(--c-muted);
}
.back:hover {
  color: var(--c-ink);
}
.checkout__title {
  margin-top: var(--s-2);
  font-family: var(--font-display);
  font-size: var(--t-h1);
  font-weight: 400;
  line-height: 0.98;
  letter-spacing: -0.03em;
}
.checkout__grid {
  display: grid;
  grid-template-columns: minmax(0, 1fr) minmax(360px, 440px);
  gap: clamp(32px, 6vw, 112px);
  align-items: start;
}
.checkout__main {
  display: flex;
  flex-direction: column;
  gap: var(--s-10);
}
.banner ul {
  margin-top: var(--s-2);
  padding-left: var(--s-4);
}
.muted {
  color: var(--c-muted);
  font-weight: 500;
}

/* Sections */
.section {
  display: flex;
  flex-direction: column;
  gap: var(--s-5);
  border: none;
  min-width: 0;
}
.section__title {
  font-family: var(--font-display);
  font-size: var(--t-h3);
  line-height: 1.2;
  font-weight: 400;
  letter-spacing: -0.01em;
  padding-bottom: var(--s-3);
  margin-bottom: var(--s-5);
  border-bottom: 1px solid var(--c-ink);
  width: 100%;
}
.row {
  display: grid;
  grid-template-columns: 160px 1fr;
  gap: var(--s-4);
}

/* Items */
.items {
  list-style: none;
}
.item {
  display: grid;
  grid-template-columns: 64px 1fr auto;
  gap: var(--s-4);
  padding: var(--s-4) 0;
  border-bottom: 1px solid var(--c-border);
}
.item:first-child {
  padding-top: 0;
}
.item__thumb {
  display: grid;
  place-items: center;
  width: 64px;
  height: 80px;
  padding: var(--s-2);
  overflow: hidden;
  background: var(--c-media);
}
.item__thumb:has(.product-image) {
  padding: 0;
}
.item__info {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: var(--s-1);
  min-width: 0;
}
.item__name {
  font-size: 14px;
  font-weight: 500;
}
.item__meta {
  margin-bottom: var(--s-2);
  font-size: 13px;
  color: var(--c-muted);
}
.item__end {
  display: flex;
  flex-direction: column;
  align-items: flex-end;
  justify-content: space-between;
}
.item__total {
  font-size: 14px;
  font-weight: 600;
}
.item__end .icon-btn {
  margin-right: calc(var(--s-3) * -1);
  color: var(--c-muted);
}
.item__end .icon-btn:hover {
  color: var(--c-negative);
}

/* Summary */
.summary {
  position: sticky;
  top: calc(var(--header-h) + var(--s-8));
  background: var(--c-surface);
  border-top: 1px solid var(--c-ink);
}
.summary__toggle {
  display: none;
}
.summary__body {
  display: flex;
  flex-direction: column;
  gap: var(--s-5);
  padding: var(--s-6);
}
.summary__title {
  font-family: var(--font-display);
  font-size: var(--t-h3);
  font-weight: 400;
  line-height: 1.2;
}
.mini {
  list-style: none;
  display: grid;
  gap: var(--s-2);
  font-size: 13px;
}
.mini li {
  display: flex;
  justify-content: space-between;
  gap: var(--s-3);
}
.mini__name {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.coupon {
  display: flex;
  flex-direction: column;
  gap: var(--s-2);
  padding-top: var(--s-5);
  border-top: 1px solid var(--c-border);
}
.coupon__row {
  display: flex;
  gap: var(--s-2);
}
.coupon__input {
  text-transform: uppercase;
  letter-spacing: 0.08em;
}
.coupon__input::placeholder {
  letter-spacing: 0.08em;
}
.coupon__applied {
  display: flex;
  align-items: center;
  justify-content: space-between;
  min-height: 44px;
  padding: 0 var(--s-4);
  background: var(--c-positive-tint);
  color: var(--c-positive);
  border-radius: var(--r-md);
  font-size: 14px;
  font-weight: 500;
}
.coupon__applied .text-btn {
  color: var(--c-positive);
}

.totals {
  display: grid;
  gap: var(--s-2);
  padding-top: var(--s-5);
  border-top: 1px solid var(--c-border);
  font-size: 14px;
}
.totals__row {
  display: flex;
  justify-content: space-between;
  gap: var(--s-3);
}
.totals__row dt {
  color: var(--c-ink-2);
}
.totals__row dd.is-free {
  color: var(--c-positive);
  font-weight: 500;
}
.totals__row--discount {
  margin: 0 calc(var(--s-2) * -1);
  padding: var(--s-2);
  background: var(--c-positive-tint);
  border-radius: var(--r-sm);
}
.totals__row--discount dt,
.totals__row--discount dd {
  color: var(--c-positive);
  font-weight: 500;
}
.totals__row--total {
  margin-top: var(--s-2);
  padding-top: var(--s-3);
  border-top: 1px solid var(--c-border);
  font-size: 20px;
  line-height: 28px;
}
.totals__row--total dt,
.totals__row--total dd {
  color: var(--c-ink);
  font-weight: 700;
}
.disclaimer {
  font-size: 12px;
  line-height: 18px;
  color: var(--c-muted);
}

.spinner {
  width: 14px;
  height: 14px;
  border: 1.5px solid var(--c-border-strong);
  border-top-color: var(--c-ink);
  border-radius: 50%;
  animation: spin 700ms linear infinite;
}
.spinner--light {
  border-color: var(--c-on-ink-rule);
  border-top-color: var(--c-on-ink);
}
@keyframes spin {
  to {
    transform: rotate(360deg);
  }
}

/* Skeleton */
.sk-col {
  display: flex;
  flex-direction: column;
  gap: var(--s-5);
}
.sk-card {
  display: flex;
  flex-direction: column;
  gap: var(--s-4);
  padding: var(--s-6);
  border: 1px solid var(--c-border);
  border-radius: var(--r-md);
  background: var(--c-surface);
}

@media (max-width: 900px) {
  .checkout__grid {
    grid-template-columns: 1fr;
    gap: var(--s-8);
  }
  .summary {
    position: static;
  }
  .summary__toggle {
    display: flex;
    justify-content: space-between;
    align-items: center;
    width: 100%;
    min-height: 56px;
    padding: 0 var(--s-5);
    border: none;
    background: none;
    font: inherit;
    font-size: 14px;
    color: var(--c-ink);
    cursor: pointer;
  }
  .summary__body {
    display: none;
    border-top: 1px solid var(--c-border);
  }
  .summary__body.is-open {
    display: flex;
  }
  .summary__title {
    display: none;
  }
  /* Submit must stay reachable even when the summary is collapsed. */
  .summary__body:not(.is-open) {
    display: flex;
    padding-top: 0;
  }
  .summary__body:not(.is-open) > :not(.btn) {
    display: none;
  }
  .row {
    grid-template-columns: 1fr 1fr;
  }
}
</style>
