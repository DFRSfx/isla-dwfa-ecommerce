<script setup lang="ts">
import { ref, computed, onMounted } from 'vue'
import { useRouter, RouterLink } from 'vue-router'
import { get, post, ApiError } from '@/api/client'
import type { Paginated, Product } from '@/types'

const router = useRouter()

const availableProducts = ref<Product[]>([])
const loadingProducts = ref(true)

interface OrderLine {
  product: number
  quantity: number
}

interface ValidatedCoupon {
  id?: number
  code: string
  discount_percent: number
}

const shippingAddress = ref('')
const lines = ref<OrderLine[]>([{ product: 0, quantity: 1 }])
const fieldErrors = ref<Record<string, string>>({})
const generalError = ref<string | null>(null)
const submitting = ref(false)

const couponCode = ref('')
const couponValidating = ref(false)
const appliedCoupon = ref<ValidatedCoupon | null>(null)
const couponError = ref<string | null>(null)

onMounted(async () => {
  try {
    const data = await get<Paginated<Product>>('/api/v1/products/', {
      page: 1,
    })
    availableProducts.value = data.results
    const firstLine = lines.value[0]
    const firstProd = data.results[0]
    if (firstLine && firstProd) {
      firstLine.product = firstProd.id
    }
  } catch {
    generalError.value = 'Falha ao carregar lista de produtos disponíveis.'
  } finally {
    loadingProducts.value = false
  }
})

function addLine() {
  const defaultProdId = availableProducts.value[0]?.id ?? 0
  lines.value.push({ product: defaultProdId, quantity: 1 })
}

function removeLine(idx: number) {
  lines.value.splice(idx, 1)
}

async function applyCoupon() {
  couponError.value = null
  if (!couponCode.value.trim()) return

  couponValidating.value = true
  try {
    const res = await post<{
      valid: boolean
      id?: number
      code: string
      discount_percent: number
    }>('/api/v1/coupons/validate/', {
      code: couponCode.value.trim(),
    })
    appliedCoupon.value = {
      id: res.id,
      code: res.code,
      discount_percent: res.discount_percent,
    }
  } catch (e) {
    if (e instanceof ApiError && e.problem && typeof e.problem === 'object') {
      const p = e.problem as Record<string, unknown>
      couponError.value = String(p.code || p.detail || 'Cupão inválido.')
    } else if (e instanceof Error) {
      couponError.value = e.message
    } else {
      couponError.value = 'Erro ao validar cupão.'
    }
    appliedCoupon.value = null
  } finally {
    couponValidating.value = false
  }
}

function removeCoupon() {
  appliedCoupon.value = null
  couponCode.value = ''
  couponError.value = null
}

const estimatedSubtotal = computed(() => {
  return lines.value.reduce((sum, line) => {
    const prod = availableProducts.value.find((p) => p.id === line.product)
    const price = prod ? Number(prod.price) : 0
    return sum + price * line.quantity
  }, 0)
})

const estimatedDiscount = computed(() => {
  if (!appliedCoupon.value) return 0
  return (estimatedSubtotal.value * appliedCoupon.value.discount_percent) / 100
})

const estimatedTotal = computed(() => {
  return Math.max(0, estimatedSubtotal.value - estimatedDiscount.value).toFixed(2)
})

async function submitOrder() {
  fieldErrors.value = {}
  generalError.value = null

  if (!shippingAddress.value.trim()) {
    fieldErrors.value.shipping_address = 'A morada de envio é obrigatória.'
    return
  }

  if (lines.value.length === 0) {
    generalError.value = 'Adicione pelo menos um produto à encomenda.'
    return
  }

  submitting.value = true
  try {
    await post('/api/v1/orders/', {
      shipping_address: shippingAddress.value,
      items: lines.value,
      coupon: appliedCoupon.value?.id,
    })
    router.push({ name: 'orders' })
  } catch (e) {
    if (e instanceof ApiError && e.problem && typeof e.problem === 'object') {
      const p = e.problem as Record<string, unknown>
      if (p.shipping_address) {
        fieldErrors.value.shipping_address = Array.isArray(p.shipping_address)
          ? String(p.shipping_address[0])
          : String(p.shipping_address)
      }
      if (p.items) {
        fieldErrors.value.items = Array.isArray(p.items)
          ? p.items
              .map((it: unknown) =>
                typeof it === 'object' ? JSON.stringify(it) : String(it),
              )
              .join('; ')
          : String(p.items)
      }
      if (p.coupon) {
        couponError.value = Array.isArray(p.coupon) ? String(p.coupon[0]) : String(p.coupon)
      }
      generalError.value =
        (p.detail as string) ||
        (p.title as string) ||
        'Erro na validação da encomenda.'
    } else if (e instanceof Error) {
      generalError.value = e.message
    } else {
      generalError.value = 'Erro desconhecido ao submeter encomenda.'
    }
  } finally {
    submitting.value = false
  }
}
</script>

<template>
  <div class="new-order-view">
    <RouterLink :to="{ name: 'orders' }" class="back-link">‹ Voltar às Encomendas</RouterLink>

    <h2>Nova Encomenda</h2>

    <div v-if="loadingProducts" class="loading">A carregar catálogo...</div>
    <form v-else class="order-form" @submit.prevent="submitOrder">
      <div v-if="generalError" class="banner error">{{ generalError }}</div>

      <div class="field">
        <label for="address">Morada de Envio:</label>
        <input
          id="address"
          v-model="shippingAddress"
          type="text"
          placeholder="Ex: Rua das Flores, 123, Porto"
          required
        />
        <span v-if="fieldErrors.shipping_address" class="field-error">
          {{ fieldErrors.shipping_address }}
        </span>
      </div>

      <div class="items-section">
        <h3>Artigos da Encomenda</h3>
        <span v-if="fieldErrors.items" class="field-error">{{ fieldErrors.items }}</span>

        <div v-for="(line, idx) in lines" :key="idx" class="line-row">
          <div class="line-product">
            <label>Produto:</label>
            <select v-model.number="line.product">
              <option v-for="p in availableProducts" :key="p.id" :value="p.id">
                {{ p.name }} ({{ p.price }} € — Stock: {{ p.stock }})
              </option>
            </select>
          </div>

          <div class="line-quantity">
            <label>Quantidade:</label>
            <input v-model.number="line.quantity" type="number" min="1" required />
          </div>

          <button
            type="button"
            class="btn-remove"
            :disabled="lines.length <= 1"
            title="Remover linha"
            @click="removeLine(idx)"
          >
            ✕
          </button>
        </div>

        <button type="button" class="btn-add" @click="addLine">
          + Adicionar Artigo
        </button>
      </div>

      <div class="coupon-section">
        <h3>Cupão de Desconto (Opcional)</h3>
        <div class="coupon-row">
          <input
            v-model="couponCode"
            type="text"
            placeholder="Código do cupão (ex: NATAL2026)"
            :disabled="!!appliedCoupon || couponValidating"
            class="coupon-input"
          />
          <button
            v-if="!appliedCoupon"
            type="button"
            class="btn-coupon"
            :disabled="!couponCode.trim() || couponValidating"
            @click="applyCoupon"
          >
            {{ couponValidating ? 'A validar...' : 'Aplicar Cupão' }}
          </button>
          <button
            v-else
            type="button"
            class="btn-coupon remove"
            @click="removeCoupon"
          >
            Remover
          </button>
        </div>
        <div v-if="appliedCoupon" class="coupon-success">
          ✓ Cupão <strong>{{ appliedCoupon.code }}</strong> aplicado (-{{ appliedCoupon.discount_percent }}%)
        </div>
        <div v-if="couponError" class="field-error">
          {{ couponError }}
        </div>
      </div>

      <div class="total-box">
        <div class="summary-line">
          <span>Subtotal estimado:</span>
          <span>{{ estimatedSubtotal.toFixed(2) }} €</span>
        </div>
        <div v-if="appliedCoupon" class="summary-line discount">
          <span>Desconto ({{ appliedCoupon.discount_percent }}%):</span>
          <span>- {{ estimatedDiscount.toFixed(2) }} €</span>
        </div>
        <div class="summary-line total">
          <span>Total Estimado:</span>
          <strong>{{ estimatedTotal }} €</strong>
        </div>
        <small class="disclaimer">
          * O valor definitivo é calculado de forma vinculativa pelo servidor.
        </small>
      </div>

      <div class="form-actions">
        <button type="submit" class="btn-submit" :disabled="submitting">
          {{ submitting ? 'A criar encomenda...' : 'Submeter Encomenda' }}
        </button>
      </div>
    </form>
  </div>
</template>

<style scoped>
.new-order-view {
  max-width: 760px;
  margin: 0 auto;
  padding: 2rem 1.5rem;
}
.back-link {
  display: inline-block;
  margin-bottom: 1.5rem;
  color: #64748b;
  font-weight: 500;
}
.back-link:hover {
  color: #2563eb;
}
h2 {
  font-size: 1.75rem;
  color: #0f172a;
  margin-bottom: 1.5rem;
}
.order-form {
  background: white;
  padding: 2rem;
  border-radius: 12px;
  border: 1px solid #e2e8f0;
  box-shadow: 0 4px 6px -1px rgba(0, 0, 0, 0.05);
}
.banner.error {
  background-color: #fef2f2;
  color: #991b1b;
  border: 1px solid #fecaca;
  padding: 0.85rem 1rem;
  border-radius: 8px;
  margin-bottom: 1.5rem;
}
.field {
  display: flex;
  flex-direction: column;
  gap: 0.5rem;
  margin-bottom: 2rem;
}
.field label {
  font-weight: 600;
  color: #334155;
}
.field input {
  padding: 0.75rem 1rem;
  border: 1px solid #cbd5e1;
  border-radius: 8px;
  font-size: 1rem;
}
.field input:focus {
  outline: none;
  border-color: #2563eb;
  box-shadow: 0 0 0 3px rgba(37, 99, 235, 0.15);
}
.field-error {
  color: #dc2626;
  font-size: 0.875rem;
  margin-top: 0.35rem;
}
.items-section {
  border-top: 1px solid #f1f5f9;
  padding-top: 1.5rem;
  margin-bottom: 2rem;
}
.items-section h3,
.coupon-section h3 {
  font-size: 1.15rem;
  color: #1e293b;
  margin-bottom: 1rem;
}
.line-row {
  display: flex;
  align-items: flex-end;
  gap: 1rem;
  margin-bottom: 1rem;
}
.line-product {
  flex: 1;
}
.line-product label,
.line-quantity label {
  display: block;
  font-size: 0.875rem;
  color: #64748b;
  margin-bottom: 0.35rem;
}
.line-product select,
.line-quantity input {
  width: 100%;
  padding: 0.65rem 0.75rem;
  border: 1px solid #cbd5e1;
  border-radius: 8px;
  background-color: white;
  font-size: 0.95rem;
}
.line-quantity {
  width: 100px;
}
.btn-remove {
  padding: 0.65rem 0.85rem;
  border: 1px solid #e2e8f0;
  background: #f8fafc;
  border-radius: 8px;
  color: #64748b;
  cursor: pointer;
  font-size: 1rem;
}
.btn-remove:hover:not(:disabled) {
  background: #fee2e2;
  color: #dc2626;
  border-color: #fca5a5;
}
.btn-add {
  margin-top: 0.5rem;
  padding: 0.55rem 1rem;
  border: 1px dashed #94a3b8;
  background: transparent;
  color: #2563eb;
  border-radius: 8px;
  cursor: pointer;
  font-weight: 500;
}
.btn-add:hover {
  background: #eff6ff;
  border-color: #2563eb;
}
.coupon-section {
  border-top: 1px solid #f1f5f9;
  padding-top: 1.5rem;
  margin-bottom: 2rem;
}
.coupon-row {
  display: flex;
  gap: 0.75rem;
}
.coupon-input {
  flex: 1;
  padding: 0.65rem 0.85rem;
  border: 1px solid #cbd5e1;
  border-radius: 8px;
  font-size: 0.95rem;
  text-transform: uppercase;
}
.btn-coupon {
  padding: 0.65rem 1.25rem;
  background-color: #1e293b;
  color: white;
  border: none;
  border-radius: 8px;
  font-weight: 500;
  cursor: pointer;
}
.btn-coupon:hover:not(:disabled) {
  background-color: #0f172a;
}
.btn-coupon.remove {
  background-color: #f1f5f9;
  color: #475569;
  border: 1px solid #cbd5e1;
}
.btn-coupon.remove:hover {
  background-color: #fee2e2;
  color: #991b1b;
}
.coupon-success {
  margin-top: 0.5rem;
  color: #166534;
  background-color: #dcfce7;
  padding: 0.4rem 0.75rem;
  border-radius: 6px;
  font-size: 0.9rem;
  display: inline-block;
}
.total-box {
  background: #f8fafc;
  padding: 1.25rem;
  border-radius: 8px;
  border: 1px solid #e2e8f0;
  margin-bottom: 2rem;
}
.summary-line {
  display: flex;
  justify-content: space-between;
  margin-bottom: 0.5rem;
  color: #475569;
}
.summary-line.discount {
  color: #16a34a;
  font-weight: 500;
}
.summary-line.total {
  font-size: 1.25rem;
  color: #0f172a;
  border-top: 1px solid #e2e8f0;
  padding-top: 0.5rem;
  margin-top: 0.5rem;
}
.disclaimer {
  color: #94a3b8;
  font-size: 0.75rem;
  display: block;
  margin-top: 0.25rem;
}
.btn-submit {
  width: 100%;
  padding: 0.9rem;
  background: #2563eb;
  color: white;
  border: none;
  border-radius: 8px;
  font-size: 1.05rem;
  font-weight: 600;
  cursor: pointer;
  transition: background-color 0.15s ease;
}
.btn-submit:hover:not(:disabled) {
  background: #1d4ed8;
}
.btn-submit:disabled {
  opacity: 0.6;
  cursor: not-allowed;
}
</style>
