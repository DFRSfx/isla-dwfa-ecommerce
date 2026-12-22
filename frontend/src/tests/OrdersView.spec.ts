import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest'
import { enableAutoUnmount, flushPromises, mount } from '@vue/test-utils'
import { reactive } from 'vue'
import type { Order } from '@/types'
import { buildTrackingSteps } from '@/utils/orderTracking'

const route = reactive<{ query: Record<string, string> }>({ query: {} })
const replaceMock = vi.fn<(to: { query: Record<string, string> }) => void>((to) => {
  route.query = to.query
})
vi.mock('vue-router', () => ({
  useRoute: () => route,
  useRouter: () => ({ replace: replaceMock }),
  RouterLink: { template: '<a><slot /></a>' },
}))

const getMock = vi.fn<(path: string, query?: Record<string, unknown>) => Promise<unknown>>()
const postMock = vi.fn<(path: string) => Promise<unknown>>()
vi.mock('@/api/client', async (importOriginal) => {
  const actual = await importOriginal<typeof import('@/api/client')>()
  return {
    ...actual,
    get: (path: string, query?: Record<string, unknown>) => getMock(path, query),
    post: (path: string) => postMock(path),
  }
})

import OrdersView from '@/views/OrdersView.vue'

function order(overrides: Partial<Order> = {}): Order {
  return {
    id: 1,
    customer: 1,
    customer_username: 'ana',
    coupon: null,
    coupon_code: '',
    discount_percent: 0,
    status: 'pending',
    shipping_address: 'Rua A, 1',
    total: '30.00',
    items: [],
    created_at: '2026-11-10T10:00:00Z',
    updated_at: '2026-11-10T10:00:00Z',
    paid_at: null,
    shipped_at: null,
    cancelled_at: null,
    estimated_delivery: null,
    ...overrides,
  }
}

const page = (results: Order[], count = results.length, next: string | null = null) => ({
  count,
  next,
  previous: null,
  results,
})

describe('buildTrackingSteps', () => {
  it('usa os timestamps reais de cada estado vindos da API', () => {
    const steps = buildTrackingSteps(
      order({
        status: 'shipped',
        paid_at: '2026-11-10T11:00:00Z',
        shipped_at: '2026-11-11T09:00:00Z',
        estimated_delivery: '2026-11-13',
      }),
    )
    expect(steps.map((s) => s.isCompleted)).toEqual([true, true, true, false])
    // Paid and shipped carry different times (not one shared updated_at).
    expect(steps[1]!.timestamp).not.toBe(steps[2]!.timestamp)
    expect(steps[3]!.timestamp).toMatch(/^Previsão: 13 de novembro/)
  })

  it('encomenda pendente aguarda pagamento', () => {
    const steps = buildTrackingSteps(order())
    expect(steps[1]).toMatchObject({ isCompleted: false, timestamp: 'A aguardar pagamento' })
    expect(steps[3]!.timestamp).toBe('Após expedição')
  })

  it('encomenda cancelada tem dois passos com a data do cancelamento', () => {
    const steps = buildTrackingSteps(
      order({ status: 'cancelled', cancelled_at: '2026-11-12T08:00:00Z' }),
    )
    expect(steps).toHaveLength(2)
    expect(steps[1]!.name).toBe('Encomenda cancelada')
    expect(steps[1]!.timestamp).not.toBe('')
  })
})

describe('OrdersView', () => {
  // Mounted views share the mocked route; unmount so they stop refetching.
  enableAutoUnmount(afterEach)

  beforeEach(() => {
    route.query = {}
    getMock.mockReset()
    postMock.mockReset()
    replaceMock.mockClear()
  })

  it('carrega as encomendas da API e mostra o total', async () => {
    getMock.mockResolvedValue(page([order({ id: 7 })]))
    const wrapper = mount(OrdersView)
    await flushPromises()

    expect(getMock).toHaveBeenCalledWith('/api/v1/orders/', { status: undefined, page: undefined })
    expect(wrapper.text()).toContain('Encomenda #7')
    expect(wrapper.text()).toContain('1 encomenda')
  })

  it('o filtro de estado pede ?status= ao backend', async () => {
    getMock.mockResolvedValue(page([order()]))
    const wrapper = mount(OrdersView)
    await flushPromises()

    const shipped = wrapper.findAll('.filter').find((b) => b.text() === 'Expedidas')!
    await shipped.trigger('click')
    await flushPromises()

    expect(replaceMock).toHaveBeenLastCalledWith({ query: { status: 'shipped' } })
    expect(getMock).toHaveBeenLastCalledWith('/api/v1/orders/', { status: 'shipped', page: undefined })
    expect(shipped.attributes('aria-pressed')).toBe('true')
  })

  it('pagina com ?page= quando há mais de 20 encomendas', async () => {
    getMock.mockResolvedValue(page([order()], 45, 'next-url'))
    const wrapper = mount(OrdersView)
    await flushPromises()

    expect(wrapper.text()).toContain('Página 1 de 3')
    const next = wrapper.findAll('.pagination button').find((b) => b.text().includes('Seguintes'))!
    await next.trigger('click')
    await flushPromises()

    expect(getMock).toHaveBeenLastCalledWith('/api/v1/orders/', { status: undefined, page: 2 })
  })

  it('estado vazio de um filtro oferece "Ver todas"', async () => {
    route.query = { status: 'cancelled' }
    getMock.mockResolvedValue(page([]))
    const wrapper = mount(OrdersView)
    await flushPromises()

    expect(wrapper.text()).toContain('Sem encomendas canceladas')
  })

  it('pagar chama /pay/ e recarrega a lista do backend', async () => {
    getMock
      .mockResolvedValueOnce(page([order({ id: 3 })]))
      .mockResolvedValueOnce(page([order({ id: 3, status: 'paid', paid_at: '2026-11-11T10:00:00Z' })]))
    postMock.mockResolvedValue({})
    const wrapper = mount(OrdersView)
    await flushPromises()

    const pay = wrapper.findAll('button').find((b) => b.text().startsWith('Pagar'))!
    await pay.trigger('click')
    await flushPromises()

    expect(postMock).toHaveBeenCalledWith('/api/v1/orders/3/pay/')
    expect(getMock).toHaveBeenCalledTimes(2)
    expect(wrapper.text()).toContain('Pagamento da encomenda #3 confirmado.')
    expect(wrapper.find('button.btn--primary').exists()).toBe(false)
  })
  it('um 409 ao pagar aparece como mensagem e a lista continua visível (não é ecrã de erro)', async () => {
    const { ApiError } = await import('@/api/client')
    getMock.mockResolvedValue(page([order({ id: 5 })]))
    postMock.mockRejectedValue(
      new ApiError(409, { status: 409, title: 'Conflict', detail: 'A encomenda já foi paga.' }),
    )
    const wrapper = mount(OrdersView)
    await flushPromises()

    const pay = wrapper.findAll('button').find((b) => b.text().startsWith('Pagar'))!
    await pay.trigger('click')
    await flushPromises()

    expect(wrapper.text()).toContain('A encomenda já foi paga.')
    expect(wrapper.text()).toContain('#5')
    expect(wrapper.find('button').exists()).toBe(true)
    expect(getMock).toHaveBeenCalledTimes(1)
  })

  it('exportar relatório inicia tarefa 202, mostra progresso e apresenta o resumo final', async () => {
    vi.useFakeTimers()
    try {
      getMock
        .mockResolvedValueOnce(page([order({ id: 1 }), order({ id: 2, status: 'paid' })]))
        .mockResolvedValueOnce({
          id: 'task-123',
          state: 'PROGRESS',
          progress: { current: 1, total: 2 },
          result: null,
          error: null,
        })
        .mockResolvedValueOnce({
          id: 'task-123',
          state: 'SUCCESS',
          progress: null,
          result: { orders: 2, amount: '75.00', by_status: { pending: 1, paid: 1 } },
          error: null,
        })
      postMock.mockResolvedValue({ id: 'task-123', status_url: '/api/v1/tasks/task-123/' })

      const wrapper = mount(OrdersView)
      await flushPromises()

      const exportBtn = wrapper.find('.orders__export')
      expect(exportBtn.exists()).toBe(true)
      await exportBtn.trigger('click')
      await flushPromises()

      expect(postMock).toHaveBeenCalledWith('/api/v1/reports/orders/')
      expect(getMock).toHaveBeenCalledWith('/api/v1/tasks/task-123/', undefined)
      expect(wrapper.text()).toContain('Processadas 1 de 2 encomendas')
      expect(wrapper.find('progress').exists()).toBe(true)

      await vi.advanceTimersByTimeAsync(400)
      await flushPromises()

      expect(wrapper.text()).toContain('Relatório concluído')
      expect(wrapper.text()).toContain('2 encomendas')
      expect(wrapper.text()).toContain('75,00')
      expect(wrapper.text()).toContain('Pendente: 1')
      expect(wrapper.text()).toContain('Paga: 1')
    } finally {
      vi.useRealTimers()
    }
  })

  it('se a tarefa de relatório falhar mostra erro e permite tentar novamente', async () => {
    getMock
      .mockResolvedValueOnce(page([order({ id: 1 })]))
      .mockResolvedValueOnce({
        id: 'task-fail',
        state: 'FAILURE',
        progress: null,
        result: null,
        error: 'Worker indisponível',
      })
      .mockResolvedValueOnce({
        id: 'task-ok',
        state: 'SUCCESS',
        progress: null,
        result: { orders: 1, amount: '30.00', by_status: { pending: 1 } },
        error: null,
      })
    postMock
      .mockResolvedValueOnce({ id: 'task-fail', status_url: '/api/v1/tasks/task-fail/' })
      .mockResolvedValueOnce({ id: 'task-ok', status_url: '/api/v1/tasks/task-ok/' })

    const wrapper = mount(OrdersView)
    await flushPromises()

    await wrapper.find('.orders__export').trigger('click')
    await flushPromises()

    expect(wrapper.text()).toContain('Erro ao gerar relatório')
    expect(wrapper.text()).toContain('Worker indisponível')

    const retry = wrapper.findAll('.report-panel button').find((b) => b.text() === 'Tentar novamente')!
    await retry.trigger('click')
    await flushPromises()

    expect(postMock).toHaveBeenCalledTimes(2)
    expect(wrapper.text()).toContain('Relatório concluído')
    expect(wrapper.text()).toContain('30,00')
    expect(wrapper.text()).toContain('Descarregar CSV')
  })
})
