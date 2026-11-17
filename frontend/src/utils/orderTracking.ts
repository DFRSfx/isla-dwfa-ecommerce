import type { Order } from '@/types'

/** Um passo do acompanhamento no ecrã (tipo da interface, não da API). */
export interface OrderTrackingStep {
  name: string
  timestamp: string
  isCompleted: boolean
}

function when(iso: string | null | undefined): string {
  if (!iso) return ''
  const d = new Date(iso)
  if (Number.isNaN(d.getTime())) return ''
  return d.toLocaleString('pt-PT', {
    day: '2-digit',
    month: 'short',
    hour: '2-digit',
    minute: '2-digit',
  })
}

function day(isoDate: string | null | undefined): string {
  if (!isoDate) return ''
  // A date-only string ("2026-11-17") is parsed as UTC midnight; pin it to noon so
  // the local day never shifts.
  const d = new Date(`${isoDate}T12:00:00`)
  if (Number.isNaN(d.getTime())) return ''
  return d.toLocaleDateString('pt-PT', { day: 'numeric', month: 'long' })
}

/**
 * Builds the tracking timeline from the timestamps the API records for each status
 * change (created_at, paid_at, shipped_at, cancelled_at) and the server-computed
 * estimated_delivery. Nothing here is guessed from the current status alone.
 */
export function buildTrackingSteps(order: Order): OrderTrackingStep[] {
  const registered: OrderTrackingStep = {
    name: 'Encomenda registada',
    timestamp: when(order.created_at),
    isCompleted: true,
  }

  if (order.status === 'cancelled') {
    return [
      registered,
      {
        name: 'Encomenda cancelada',
        timestamp: when(order.cancelled_at ?? order.updated_at),
        isCompleted: true,
      },
    ]
  }

  const paid = Boolean(order.paid_at) || order.status === 'paid' || order.status === 'shipped'
  const shipped = Boolean(order.shipped_at) || order.status === 'shipped'

  return [
    registered,
    {
      name: 'Pagamento confirmado',
      timestamp: paid ? when(order.paid_at) || 'Confirmado' : 'A aguardar pagamento',
      isCompleted: paid,
    },
    {
      name: 'Expedida e em trânsito',
      timestamp: shipped ? when(order.shipped_at) || 'Em trânsito' : 'A aguardar expedição',
      isCompleted: shipped,
    },
    {
      // The API has no "delivered" status: this step is the server's estimate.
      name: 'Entregue',
      timestamp: order.estimated_delivery
        ? `Previsão: ${day(order.estimated_delivery)}`
        : shipped
          ? 'Em trânsito'
          : 'Após expedição',
      isCompleted: false,
    },
  ]
}
