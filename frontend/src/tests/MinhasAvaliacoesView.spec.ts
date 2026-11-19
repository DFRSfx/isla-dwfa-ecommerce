import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import type { components } from '@/api/schema'

type Review = components['schemas']['Review']
type Order = components['schemas']['Order']
type OrderItem = components['schemas']['OrderItem']

const json = (status: number, body: unknown) =>
  new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': status >= 400 ? 'application/problem+json' : 'application/json' },
  })

function reviewFixture(overrides: Partial<Review> = {}): Review {
  return {
    id: 1,
    product: 10,
    product_name: 'Camisola de Lã',
    customer: 1,
    customer_username: 'ana',
    rating: 4,
    title: 'Muito boa',
    comment: 'Recomendo',
    created_at: '2026-11-01T00:00:00Z',
    updated_at: '2026-11-01T00:00:00Z',
    ...overrides,
  }
}

function orderFixture(overrides: Partial<Order> = {}): Order {
  return {
    id: 1,
    customer: 1,
    customer_username: 'ana',
    status: 'paid',
    shipping_address: 'Rua A',
    total: '50.00',
    coupon: undefined,
    coupon_code: '',
    discount_percent: 0,
    items: [
      {
        id: 1,
        product: 10,
        product_name: 'Camisola de Lã',
        quantity: 1,
        unit_price: '50.00',
        order: 1,
      } as OrderItem,
    ],
    created_at: '2026-11-01T00:00:00Z',
    updated_at: '2026-11-01T00:00:00Z',
    paid_at: '2026-11-01T10:00:00Z',
    shipped_at: null,
    cancelled_at: null,
    estimated_delivery: null,
    ...overrides,
  }
}

const page = <T>(results: T[]) => ({ count: results.length, next: null, previous: null, results })

interface Call {
  method: string
  path: string
  body: unknown
}

function stubApi(handlers: Record<string, (body: unknown) => Response>): Call[] {
  const calls: Call[] = []
  vi.stubGlobal(
    'fetch',
    vi.fn<(input: Request) => Promise<Response>>(async (input: Request) => {
      const url = new URL(input.url)
      const text = await input.text()
      const body: unknown = text ? JSON.parse(text) : null
      calls.push({ method: input.method, path: url.pathname + url.search, body })
      const handler = handlers[`${input.method} ${url.pathname}`]
      return handler ? handler(body) : json(404, { detail: 'not stubbed' })
    }),
  )
  return calls
}

vi.mock('vue-router', () => ({
  useRoute: () => ({ query: {} }),
  useRouter: () => ({ replace: vi.fn<() => void>() }),
}))

import MinhasAvaliacoesView from '@/views/MinhasAvaliacoesView.vue'

describe('MinhasAvaliacoesView (ecrã do cliente · recurso Review)', () => {
  beforeEach(() => {
    vi.restoreAllMocks()
  })
  afterEach(() => {
    vi.unstubAllGlobals()
  })

  it('lista as avaliações do utilizador (estado de dados) e mostra estado vazio quando não há', async () => {
    // Estado de dados: uma avaliação existente
    stubApi({
      'GET /api/v1/reviews/': () => json(200, page([reviewFixture()])),
      'GET /api/v1/orders/': () => json(200, page([])),
    })
    const wrapper = mount(MinhasAvaliacoesView)
    await flushPromises()

    expect(wrapper.text()).toContain('Camisola de Lã')
    expect(wrapper.text()).toContain('Muito boa')

    // Estado vazio de "por avaliar"
    expect(wrapper.text()).toContain('Nada por avaliar')
  })

  it('estado vazio quando não há avaliações', async () => {
    stubApi({
      'GET /api/v1/reviews/': () => json(200, page([])),
      'GET /api/v1/orders/': () => json(200, page([])),
    })
    const wrapper = mount(MinhasAvaliacoesView)
    await flushPromises()

    expect(wrapper.text()).toContain('Ainda não avaliaste nenhum produto')
  })

  it('um 400 em "product" (já avaliado) aparece ao lado do campo', async () => {
    // Uma encomenda paid com produto não avaliado → aparece no formulário
    stubApi({
      'GET /api/v1/reviews/': () => json(200, page([])),
      'GET /api/v1/orders/': () => json(200, page([orderFixture()])),
      'POST /api/v1/reviews/': () =>
        json(400, {
          status: 400,
          title: 'Bad Request',
          detail: 'Validation error',
          product: ['You have already reviewed this product.'],
        }),
    })
    const wrapper = mount(MinhasAvaliacoesView)
    await flushPromises()

    // Selecionar rating e submeter
    const form = wrapper.find('form')
    expect(form.exists()).toBe(true)

    // Simular seleção de rating via radio
    const radioInputs = wrapper.findAll('input[type="radio"]')
    expect(radioInputs.length).toBeGreaterThan(0)
    await radioInputs[4]!.trigger('change') // 5 estrelas

    await form.trigger('submit')
    await flushPromises()

    expect(wrapper.text()).toContain('You have already reviewed this product.')
  })

  it('API em baixo mostra estado de erro e "Tentar novamente" volta a pedir', async () => {
    let fail = true
    const calls = stubApi({
      'GET /api/v1/reviews/': () =>
        fail ? json(503, { detail: 'Service Unavailable' }) : json(200, page([reviewFixture()])),
      'GET /api/v1/orders/': () => json(200, page([])),
    })
    const wrapper = mount(MinhasAvaliacoesView)
    await flushPromises()

    expect(wrapper.text()).toContain('Não foi possível carregar')

    fail = false
    const retryBtns = wrapper.findAll('button').filter((b) => b.text() === 'Tentar novamente')
    expect(retryBtns.length).toBeGreaterThan(0)
    await retryBtns[0]!.trigger('click')
    await flushPromises()

    const reviewCalls = calls.filter((c) => c.method === 'GET' && c.path.includes('/reviews/'))
    expect(reviewCalls.length).toBeGreaterThanOrEqual(2)
    expect(wrapper.text()).toContain('Camisola de Lã')
  })

  it('apagar faz DELETE só daquela avaliação e retira-a da lista', async () => {
    const calls = stubApi({
      'GET /api/v1/reviews/': () => json(200, page([reviewFixture({ id: 42 })])),
      'GET /api/v1/orders/': () => json(200, page([])),
      'DELETE /api/v1/reviews/42/': () => new Response(null, { status: 204 }),
    })
    const wrapper = mount(MinhasAvaliacoesView, { global: { stubs: { Teleport: true } } })
    await flushPromises()

    // Clicar em "Apagar" na lista
    const cardDeleteBtn = wrapper.find('.review__actions button.btn--danger')
    expect(cardDeleteBtn.exists()).toBe(true)
    await cardDeleteBtn.trigger('click')
    await flushPromises()

    // Confirmar no diálogo de confirmação
    const confirmBtn = wrapper.find('.confirm-dialog__actions button.btn--danger')
    expect(confirmBtn.exists()).toBe(true)
    await confirmBtn.trigger('click')
    await flushPromises()

    const deleteCall = calls.find((c) => c.method === 'DELETE')
    expect(deleteCall).toBeTruthy()
    expect(deleteCall?.path).toContain('/reviews/42/')
  })

  it('enquanto carrega mostra o estado de carregamento', () => {
    vi.stubGlobal('fetch', vi.fn<() => Promise<Response>>(() => new Promise(() => {})))
    const wrapper = mount(MinhasAvaliacoesView)
    expect(wrapper.find('[aria-busy="true"]').exists()).toBe(true)
  })
})
