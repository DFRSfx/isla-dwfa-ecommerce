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

const shippingAddress = ref('')
const lines = ref<OrderLine[]>([{ product: 0, quantity: 1 }])
const fieldErrors = ref<Record<string, string>>({})
const generalError = ref<string | null>(null)
const submitting = ref(false)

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

const estimatedTotal = computed(() => {
  return lines.value
    .reduce((sum, line) => {
      const prod = availableProducts.value.find((p) => p.id === line.product)
      const price = prod ? Number(prod.price) : 0
      return sum + price * line.quantity
    }, 0)
    .toFixed(2)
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
            @click="removeLine(idx)"
          >
            Remover
          </button>
        </div>

        <button type="button" class="btn-add" @click="addLine">+ Adicionar Linha</button>
      </div>

      <div class="summary">
        <p>
          Total Estimado: <strong>{{ estimatedTotal }} €</strong>
        </p>
        <small>(O total final e vinculativo é calculado pelo servidor)</small>
      </div>

      <button type="submit" :disabled="submitting" class="btn-submit">
        {{ submitting ? 'A criar encomenda...' : 'Confirmar Encomenda' }}
      </button>
    </form>
  </div>
</template>

<style scoped>
.new-order-view {
  max-width: 750px;
  margin: 0 auto;
  padding: 1.5rem;
}
.back-link {
  display: inline-block;
  margin-bottom: 1rem;
  color: #2563eb;
  text-decoration: none;
}
.order-form {
  background: white;
  border: 1px solid #e2e8f0;
  border-radius: 8px;
  padding: 2rem;
}
.field {
  margin-bottom: 1.5rem;
}
label {
  display: block;
  font-weight: 500;
  margin-bottom: 0.35rem;
  color: #334155;
}
input[type='text'],
select,
input[type='number'] {
  width: 100%;
  padding: 0.6rem;
  border: 1px solid #cbd5e1;
  border-radius: 6px;
  box-sizing: border-box;
}
.field-error {
  color: #ef4444;
  font-size: 0.85rem;
  margin-top: 0.25rem;
  display: block;
}
.banner.error {
  background: #fee2e2;
  color: #991b1b;
  padding: 0.75rem 1rem;
  border-radius: 6px;
  margin-bottom: 1.5rem;
}
.items-section {
  border-top: 1px solid #e2e8f0;
  padding-top: 1.5rem;
  margin-top: 1.5rem;
}
.line-row {
  display: flex;
  gap: 1rem;
  align-items: flex-end;
  margin-bottom: 1rem;
}
.line-product {
  flex: 3;
}
.line-quantity {
  flex: 1;
}
.btn-remove {
  background: #fee2e2;
  color: #991b1b;
  border: 1px solid #fecaca;
  padding: 0.6rem 0.8rem;
  border-radius: 6px;
  cursor: pointer;
}
.btn-remove:disabled {
  opacity: 0.4;
  cursor: not-allowed;
}
.btn-add {
  background: #f1f5f9;
  border: 1px dashed #94a3b8;
  padding: 0.5rem 1rem;
  border-radius: 6px;
  cursor: pointer;
  margin-top: 0.5rem;
}
.summary {
  margin-top: 2rem;
  padding: 1rem;
  background: #f8fafc;
  border-radius: 6px;
  text-align: right;
}
.summary p {
  font-size: 1.25rem;
  margin: 0;
}
.btn-submit {
  width: 100%;
  margin-top: 1.5rem;
  background: #10b981;
  color: white;
  padding: 0.8rem;
  border: none;
  border-radius: 6px;
  font-size: 1rem;
  font-weight: 600;
  cursor: pointer;
}
.btn-submit:disabled {
  opacity: 0.6;
  cursor: not-allowed;
}
</style>
