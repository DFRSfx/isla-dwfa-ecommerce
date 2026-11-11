<script setup lang="ts">
import { ref } from 'vue'
import { RouterLink } from 'vue-router'
import { get, post, ApiError } from '@/api/client'
import { useFetch } from '@/composables/useFetch'
import OrderStatusBadge from '@/components/OrderStatusBadge.vue'
import OrderTracking from '@/components/OrderTracking.vue'
import type { Paginated, Order, OrderStatus, OrderTrackingStep } from '@/types'

const actionMessage = ref<string | null>(null)
const actionError = ref<string | null>(null)
const payingId = ref<number | null>(null)

function getOrderTrackingSteps(order: Order): OrderTrackingStep[] {
  const createdAtStr = new Date(order.created_at).toLocaleString('pt-PT', {
    day: '2-digit',
    month: 'short',
    hour: '2-digit',
    minute: '2-digit',
  })
  const updatedAtStr = order.updated_at
    ? new Date(order.updated_at).toLocaleString('pt-PT', {
        day: '2-digit',
        month: 'short',
        hour: '2-digit',
        minute: '2-digit',
      })
    : ''

  if (order.status === 'cancelled') {
    return [
      {
        name: 'Encomenda Registada',
        timestamp: createdAtStr,
        isCompleted: true,
      },
      {
        name: 'Encomenda Cancelada',
        timestamp: updatedAtStr || 'Cancelada',
        isCompleted: true,
      },
    ]
  }

  const isPaid = order.status === 'paid' || order.status === 'shipped'
  const isShipped = order.status === 'shipped'

  return [
    {
      name: 'Encomenda Registada',
      timestamp: createdAtStr,
      isCompleted: true,
    },
    {
      name: 'Pagamento Confirmado',
      timestamp: isPaid ? (updatedAtStr || 'Confirmado') : 'A aguardar pagamento',
      isCompleted: isPaid,
    },
    {
      name: 'Expedida e em Trânsito',
      timestamp: isShipped ? (updatedAtStr || 'Em trânsito') : 'A aguardar expedição',
      isCompleted: isShipped,
    },
    {
      name: 'Entregue',
      timestamp: isShipped ? 'Estimativa: 24h a 48h' : 'Pendente de expedição',
      isCompleted: false,
    },
  ]
}

const { data, status, error, reload } = useFetch<Paginated<Order>>(() =>
  get('/api/v1/orders/'),
)

async function pay(orderId: number) {
  payingId.value = orderId
  actionMessage.value = null
  actionError.value = null
  try {
    await post(`/api/v1/orders/${orderId}/pay/`)
    actionMessage.value = `Encomenda #${orderId} paga com sucesso.`
    await reload()
  } catch (e) {
    if (e instanceof ApiError && e.status === 409) {
      actionError.value =
        e.message || `A encomenda #${orderId} já não se encontra pendente.`
    } else if (e instanceof Error) {
      actionError.value = e.message
    } else {
      actionError.value = 'Falha ao processar pagamento.'
    }
  } finally {
    payingId.value = null
  }
}
</script>

<template>
  <div class="orders-view">
    <header class="header">
      <h2>As Minhas Encomendas</h2>
      <RouterLink :to="{ name: 'new-order' }" class="btn-new">
        + Nova Encomenda
      </RouterLink>
    </header>

    <div v-if="actionMessage" class="banner success">{{ actionMessage }}</div>
    <div v-if="actionError" class="banner error">{{ actionError }}</div>

    <div v-if="status === 'loading'" class="loading">A carregar encomendas...</div>
    <div v-else-if="status === 'error'" class="error">
      <p>{{ error }}</p>
      <button @click="reload">Tentar novamente</button>
    </div>
    <div v-else-if="data" class="content">
      <p v-if="data.results.length === 0" class="empty">
        Ainda não tem encomendas registadas.
      </p>
      <div v-else class="orders-list">
        <article v-for="order in data.results" :key="order.id" class="order-card">
          <div class="order-header">
            <div>
              <h3>Encomenda #{{ order.id }}</h3>
              <p class="date">{{ new Date(order.created_at).toLocaleString() }}</p>
            </div>
            <OrderStatusBadge :status="order.status as OrderStatus" />
          </div>

          <div class="order-body">
            <p><strong>Morada de Envio:</strong> {{ order.shipping_address }}</p>
            <p v-if="order.total"><strong>Total:</strong> {{ order.total }} €</p>
            <p v-if="order.coupon_code" class="order-coupon">
              🏷️ Cupão aplicado: <strong>{{ order.coupon_code }}</strong> (-{{ order.discount_percent }}%)
            </p>

            <ul v-if="order.items && order.items.length" class="items-list">
              <li v-for="item in order.items" :key="item.id">
                {{ item.quantity }}x {{ item.product_name }} ({{ item.unit_price }} €)
              </li>
            </ul>

            <div class="order-tracking-wrapper">
              <h4 class="tracking-heading">Acompanhamento do Pedido</h4>
              <OrderTracking :steps="getOrderTrackingSteps(order)" />
            </div>
          </div>

          <div v-if="order.status === 'pending'" class="order-actions">
            <button
              :disabled="payingId === order.id"
              class="btn-pay"
              @click="pay(order.id)"
            >
              {{ payingId === order.id ? 'A processar...' : 'Pagar' }}
            </button>
          </div>
        </article>
      </div>
    </div>
  </div>
</template>

<style scoped>
.orders-view {
  max-width: 900px;
  margin: 0 auto;
  padding: 1.5rem;
}
.header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 1.5rem;
}
.btn-new {
  background: #10b981;
  color: white;
  padding: 0.5rem 1rem;
  border-radius: 6px;
  text-decoration: none;
  font-weight: 600;
}
.banner {
  padding: 0.75rem 1rem;
  border-radius: 6px;
  margin-bottom: 1rem;
}
.banner.success {
  background: #d1fae5;
  color: #065f46;
}
.banner.error {
  background: #fee2e2;
  color: #991b1b;
}
.order-card {
  background: white;
  border: 1px solid #e2e8f0;
  border-radius: 8px;
  padding: 1.25rem;
  margin-bottom: 1rem;
}
.order-header {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  margin-bottom: 0.75rem;
}
.date {
  color: #64748b;
  font-size: 0.85rem;
  margin-top: 0.25rem;
}
.order-coupon {
  color: #15803d !important;
  font-weight: 500;
  background-color: #f0fdf4;
  display: inline-block;
  padding: 0.2rem 0.5rem;
  border-radius: 4px;
  margin-top: 0.25rem;
}
.order-actions {
  margin-top: 1rem;
  border-top: 1px solid #f1f5f9;
  padding-top: 0.75rem;
}
.btn-pay {
  background: #2563eb;
  color: white;
  border: none;
  padding: 0.5rem 1.25rem;
  border-radius: 6px;
  cursor: pointer;
  font-weight: 600;
}
.btn-pay:disabled {
  opacity: 0.6;
  cursor: not-allowed;
}
.items-list {
  margin: 0.5rem 0;
  padding-left: 1.25rem;
  color: #475569;
}
.order-tracking-wrapper {
  margin-top: 1.25rem;
  padding-top: 1rem;
  border-top: 1px solid #f1f5f9;
}
.tracking-heading {
  font-size: 0.8rem;
  text-transform: uppercase;
  letter-spacing: 0.05em;
  color: #64748b;
  margin-bottom: 0.75rem;
  font-weight: 600;
}
</style>
