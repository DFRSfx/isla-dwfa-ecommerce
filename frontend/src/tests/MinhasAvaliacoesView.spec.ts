import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { reactive } from 'vue'
import type { components } from '@/api/schema'

type Review = components['schemas']['Review']
type Order = components['schemas']['Order']
type OrderItem = components['schemas']['OrderItem']

const route = reactive<{ query: Record<string, string> }>({ query: {} })
vi.mock('vue-router', () => ({
  useRoute: () => route,
  useRouter: () => ({ replace: (to: { query: Record<string, string> }) => (route.query = to.query) }),
}))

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

import MinhasAvaliacoesView from '@/views/MinhasAvaliacoesView.vue'

describe('MinhasAvaliacoesView (ecrã do cliente · recurso Review)', () => {
  beforeEach(() => {
    vi.restoreAllMocks()
    route.query = {}
  })
  afterEach(() => {
    vi.unstubAllGlobals()
  })

  it('lista as avaliações do utilizador com ?mine=true e mostra estado vazio em "Por avaliar"', async () => {
    const calls = stubApi({
      'GET /api/v1/reviews/': () => json(200, page([reviewFixture()])),
      'GET /api/v1/orders/': () => json(200, page([])),
    })
    const wrapper = mount(MinhasAvaliacoesView)
    await flushPromises()

    const reviewCall = calls.find((c) => c.method === 'GET' && c.path.startsWith('/api/v1/reviews/'))
    expect(reviewCall?.path).toBe('/api/v1/reviews/?mine=true')
    expect(wrapper.text()).toContain('Camisola de Lã')
    expect(wrapper.text()).toContain('Muito boa')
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

  it('cria avaliação (POST), mantém aviso de sucesso visível e move o produto para "As minhas avaliações"', async () => {
    let reviews: Review[] = []
    const calls = stubApi({
      'GET /api/v1/reviews/': () => json(200, page(reviews)),
      'GET /api/v1/orders/': () => json(200, page([orderFixture()])),
      'POST /api/v1/reviews/': (body) => {
        const created = reviewFixture({
          id: 99,
          rating: 5,
          title: 'Excelente',
          comment: 'Quentinha',
        })
        reviews = [created]
        return json(201, { ...created, ...(body as object) })
      },
    })
    const wrapper = mount(MinhasAvaliacoesView)
    await flushPromises()

    const radioInputs = wrapper.findAll('input[type="radio"]')
    await radioInputs[4]!.trigger('change')
    await wrapper.find('#title-10').setValue('Excelente')
    await wrapper.find('#comment-10').setValue('Quentinha')
    await wrapper.find('form').trigger('submit')
    await flushPromises()

    const postCall = calls.find((c) => c.method === 'POST')
    expect(postCall?.body).toEqual({
      product: 10,
      rating: 5,
      title: 'Excelente',
      comment: 'Quentinha',
    })
    // Aviso de sucesso mantém-se visível mesmo depois de o produto sair de "Por avaliar"
    expect(wrapper.find('[role="status"]').text()).toContain('Avaliação submetida com sucesso!')
    expect(wrapper.text()).toContain('Nada por avaliar')
    expect(wrapper.text()).toContain('Excelente')
  })

  it('erros 400 em "rating" e "product" aparecem com atributos de acessibilidade', async () => {
    stubApi({
      'GET /api/v1/reviews/': () => json(200, page([])),
      'GET /api/v1/orders/': () => json(200, page([orderFixture()])),
      'POST /api/v1/reviews/': () =>
        json(400, {
          status: 400,
          title: 'Bad Request',
          detail: 'Validation error',
          rating: ['Rating must be between 1 and 5.'],
          product: ['You have already reviewed this product.'],
        }),
    })
    const wrapper = mount(MinhasAvaliacoesView)
    await flushPromises()

    await wrapper.find('form').trigger('submit')
    await flushPromises()

    const radiogroup = wrapper.find('[role="radiogroup"]')
    expect(radiogroup.attributes('aria-invalid')).toBe('true')
    expect(radiogroup.attributes('aria-describedby')).toBe('rating-err-10')
    expect(wrapper.find('#rating-err-10').text()).toContain('Rating must be between 1 and 5.')
    expect(wrapper.find('#product-err-10').attributes('role')).toBe('alert')
    expect(wrapper.find('#product-err-10').text()).toContain('You have already reviewed this product.')
  })

  it('editar (PATCH) mantém produto só de leitura, permite limpar título e mostra aviso de sucesso', async () => {
    let current = reviewFixture({ id: 7, rating: 4, title: 'Antigo', comment: 'Texto' })
    const calls = stubApi({
      'GET /api/v1/reviews/': () => json(200, page([current])),
      'GET /api/v1/orders/': () => json(200, page([])),
      'PATCH /api/v1/reviews/7/': (body) => {
        const patch = body as Partial<Review>
        current = { ...current, ...patch }
        return json(200, current)
      },
    })
    const wrapper = mount(MinhasAvaliacoesView)
    await flushPromises()

    const editBtn = wrapper.findAll('button').find((b) => b.text() === 'Editar')
    expect(editBtn).toBeTruthy()
    await editBtn!.trigger('click')
    await flushPromises()

    expect(wrapper.find('.input--readonly').text()).toContain('Camisola de Lã')
    await wrapper.find('#edit-title').setValue('')
    await wrapper.find('#edit-comment').setValue('Atualizado')
    const editRadios = wrapper.findAll('input[name="edit-rating"]')
    await editRadios[2]!.trigger('change') // 3 estrelas
    await wrapper.find('form').trigger('submit')
    await flushPromises()

    const patchCall = calls.find((c) => c.method === 'PATCH')
    expect(patchCall?.path).toBe('/api/v1/reviews/7/')
    expect(patchCall?.body).toEqual({ rating: 3, title: '', comment: 'Atualizado' })
    expect(patchCall?.body).not.toHaveProperty('product')
    // Aviso mantém-se visível depois de fechar o formulário de edição
    expect(wrapper.find('[role="status"]').text()).toContain('Avaliação atualizada.')
    expect(wrapper.text()).toContain('Atualizado')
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

  it('apagar faz DELETE só daquela avaliação, retira-a do DOM e fecha diálogo com Escape', async () => {
    let reviews: Review[] = [reviewFixture({ id: 42, title: 'Para apagar' })]
    const calls = stubApi({
      'GET /api/v1/reviews/': () => json(200, page(reviews)),
      'GET /api/v1/orders/': () => json(200, page([])),
      'DELETE /api/v1/reviews/42/': () => {
        reviews = []
        return new Response(null, { status: 204 })
      },
    })
    const wrapper = mount(MinhasAvaliacoesView, { global: { stubs: { Teleport: true } } })
    await flushPromises()

    // Abrir diálogo e fechar com Escape
    await wrapper.find('.review__actions button.btn--danger').trigger('click')
    await flushPromises()
    expect(wrapper.find('[role="dialog"]').exists()).toBe(true)
    document.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape' }))
    await flushPromises()
    expect(wrapper.find('[role="dialog"]').exists()).toBe(false)

    // Reabrir e confirmar eliminação
    await wrapper.find('.review__actions button.btn--danger').trigger('click')
    await flushPromises()
    await wrapper.find('.confirm-dialog__actions button.btn--danger').trigger('click')
    await flushPromises()

    const deleteCall = calls.find((c) => c.method === 'DELETE')
    expect(deleteCall?.path).toBe('/api/v1/reviews/42/')
    expect(wrapper.text()).not.toContain('Para apagar')
    expect(wrapper.text()).toContain('Ainda não avaliaste nenhum produto')
    expect(wrapper.find('[role="status"]').text()).toContain('Avaliação apagada.')
  })

  it('erro ao apagar (DELETE 403) mostra alerta ao utilizador sem esconder a avaliação', async () => {
    stubApi({
      'GET /api/v1/reviews/': () => json(200, page([reviewFixture({ id: 42, title: 'Fica cá' })])),
      'GET /api/v1/orders/': () => json(200, page([])),
      'DELETE /api/v1/reviews/42/': () => json(403, { detail: 'You do not have permission.' }),
    })
    const wrapper = mount(MinhasAvaliacoesView, { global: { stubs: { Teleport: true } } })
    await flushPromises()

    await wrapper.find('.review__actions button.btn--danger').trigger('click')
    await flushPromises()
    await wrapper.find('.confirm-dialog__actions button.btn--danger').trigger('click')
    await flushPromises()

    expect(wrapper.find('[role="alert"]').text()).toContain('You do not have permission.')
    expect(wrapper.text()).toContain('Fica cá')
  })

  it('enquanto carrega mostra o estado de carregamento', () => {
    vi.stubGlobal('fetch', vi.fn<() => Promise<Response>>(() => new Promise(() => {})))
    const wrapper = mount(MinhasAvaliacoesView)
    expect(wrapper.find('[aria-busy="true"]').exists()).toBe(true)
  })

  it('suporta navegação com paginação (?page=) e botões do pager', async () => {
    route.query = { page: '2' }
    const calls = stubApi({
      'GET /api/v1/reviews/': () =>
        json(200, {
          count: 25,
          next: null,
          previous: 'http://localhost/api/v1/reviews/?mine=true&page=1',
          results: [reviewFixture({ id: 21, title: 'Rev na página 2' })],
        }),
      'GET /api/v1/orders/': () => json(200, page([])),
    })
    const wrapper = mount(MinhasAvaliacoesView)
    await flushPromises()

    const reviewCall = calls.find((c) => c.method === 'GET' && c.path.includes('page=2'))
    expect(reviewCall).toBeTruthy()
    expect(wrapper.text()).toContain('Página 2')
    expect(wrapper.text()).toContain('Rev na página 2')

    // Clicar em "Anterior"
    const prevBtn = wrapper.findAll('.pager button').find((b) => b.text() === 'Anterior')
    expect(prevBtn?.attributes('disabled')).toBeUndefined()
    await prevBtn!.trigger('click')
    await flushPromises()

    expect(route.query.page).toBeUndefined()
  })

  it('POST /api/v1/reviews/ com 409 Conflict mostra alerta da API e preserva título/comentário do formulário', async () => {
    stubApi({
      'GET /api/v1/reviews/': () => json(200, page([])),
      'GET /api/v1/orders/': () => json(200, page([orderFixture()])),
      'POST /api/v1/reviews/': () =>
        json(409, {
          status: 409,
          title: 'Conflict',
          detail: 'Já avaliou este produto.',
        }),
    })
    const wrapper = mount(MinhasAvaliacoesView)
    await flushPromises()

    const radioInputs = wrapper.findAll('input[type="radio"]')
    await radioInputs[4]!.trigger('change')
    await wrapper.find('#title-10').setValue('Quase perfeita')
    await wrapper.find('#comment-10').setValue('Muito confortável')
    await wrapper.find('form').trigger('submit')
    await flushPromises()

    expect(wrapper.find('[role="alert"]').text()).toContain('Já avaliou este produto.')
    expect((wrapper.find('#title-10').element as HTMLInputElement).value).toBe('Quase perfeita')
    expect((wrapper.find('#comment-10').element as HTMLTextAreaElement).value).toBe('Muito confortável')
  })

  it('PATCH /api/v1/reviews/1/ com 403 Forbidden mostra alerta e mantém a avaliação original na lista', async () => {
    stubApi({
      'GET /api/v1/reviews/': () =>
        json(200, page([reviewFixture({ id: 1, title: 'Título original', comment: 'Comentário original' })])),
      'GET /api/v1/orders/': () => json(200, page([])),
      'PATCH /api/v1/reviews/1/': () =>
        json(403, {
          status: 403,
          title: 'Forbidden',
          detail: 'Não tem permissão para editar esta avaliação.',
        }),
    })
    const wrapper = mount(MinhasAvaliacoesView)
    await flushPromises()

    await wrapper.findAll('button').find((b) => b.text() === 'Editar')!.trigger('click')
    await flushPromises()
    await wrapper.find('#edit-title').setValue('Título alterado')
    await wrapper.find('form').trigger('submit')
    await flushPromises()

    expect(wrapper.find('[role="alert"]').text()).toContain('Não tem permissão para editar esta avaliação.')

    const cancelBtn = wrapper.findAll('button').find((b) => b.text() === 'Cancelar')
    expect(cancelBtn).toBeTruthy()
    await cancelBtn!.trigger('click')
    await flushPromises()

    expect(wrapper.text()).toContain('Título original')
    expect(wrapper.text()).toContain('Comentário original')
    expect(wrapper.text()).not.toContain('Título alterado')
  })

  it('GET /api/v1/reviews/ com 503 Service Unavailable mostra erro e recarrega a lista após Retry', async () => {
    let unavailable = true
    const calls = stubApi({
      'GET /api/v1/reviews/': () =>
        unavailable
          ? json(503, { status: 503, title: 'Service Unavailable', detail: 'Serviço temporariamente indisponível.' })
          : json(200, page([reviewFixture({ id: 1, title: 'Avaliação recuperada' })])),
      'GET /api/v1/orders/': () => json(200, page([])),
    })
    const wrapper = mount(MinhasAvaliacoesView)
    await flushPromises()

    const alert = wrapper.find('[role="alert"]')
    expect(alert.exists()).toBe(true)
    expect(alert.text()).toContain('Não foi possível carregar')

    unavailable = false
    const retryBtn = wrapper.findAll('button').find((b) => b.text() === 'Tentar novamente')
    expect(retryBtn).toBeTruthy()
    await retryBtn!.trigger('click')
    await flushPromises()

    expect(calls.filter((c) => c.method === 'GET' && c.path.includes('/reviews/')).length).toBeGreaterThanOrEqual(2)
    expect(wrapper.text()).toContain('Avaliação recuperada')
  })
})
