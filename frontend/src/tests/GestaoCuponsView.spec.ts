import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { reactive } from 'vue'
import type { components } from '@/api/schema'
import { useFeaturedCoupon } from '@/stores/featuredCoupon'

type Coupon = components['schemas']['Coupon']

const route = reactive<{ query: Record<string, string> }>({ query: {} })
vi.mock('vue-router', () => ({
  useRoute: () => route,
  useRouter: () => ({ replace: (to: { query: Record<string, string> }) => (route.query = to.query) }),
}))

import GestaoCuponsView from '@/views/GestaoCuponsView.vue'

function coupon(overrides: Partial<Coupon> = {}): Coupon {
  return {
    id: 1,
    code: 'BEMVINDO10',
    discount_percent: 10,
    valid_from: '2026-11-01T00:00:00Z',
    valid_to: '2026-12-31T23:59:00Z',
    max_uses: 100,
    times_used: 5,
    is_active: true,
    is_featured: false,
    is_valid: true,
    created_at: '2026-11-01T00:00:00Z',
    ...overrides,
  }
}

const page = (results: Coupon[]) => ({ count: results.length, next: null, previous: null, results })

const json = (status: number, body: unknown) =>
  new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': status >= 400 ? 'application/problem+json' : 'application/json' },
  })

interface Call {
  method: string
  path: string
  body: unknown
}

/** Fake API: answers by "METHOD /path" and records every request the screen makes. */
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

async function fillForm(wrapper: ReturnType<typeof mount>) {
  await wrapper.find('#cp-code').setValue('natal25')
  await wrapper.find('#cp-discount').setValue('25')
  await wrapper.find('#cp-from').setValue('2026-12-01T00:00')
  await wrapper.find('#cp-to').setValue('2026-12-26T00:00')
  await wrapper.find('#cp-max').setValue('50')
}

describe('GestaoCuponsView (ecrã do gestor · recurso Coupon)', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    route.query = {}
  })
  afterEach(() => {
    vi.unstubAllGlobals()
  })

  it('enquanto carrega mostra o estado de carregamento', () => {
    vi.stubGlobal('fetch', vi.fn<() => Promise<Response>>(() => new Promise(() => {})))
    const wrapper = mount(GestaoCuponsView)
    expect(wrapper.find('[aria-busy="true"]').exists()).toBe(true)
  })

  it('lista os cupões com código, desconto, utilizações e estado', async () => {
    stubApi({
      'GET /api/v1/coupons/': () =>
        json(200, page([coupon(), coupon({ id: 2, code: 'FIM', is_active: false, is_valid: false })])),
    })
    const wrapper = mount(GestaoCuponsView)
    await flushPromises()

    const rows = wrapper.findAll('tbody tr')
    expect(rows).toHaveLength(2)
    expect(rows[0]!.text()).toContain('BEMVINDO10')
    expect(rows[0]!.text()).toContain('10%')
    expect(rows[0]!.text()).toContain('5 / 100')
    expect(rows[0]!.text()).toContain('Válido')
    expect(rows[1]!.text()).toContain('Inativo')
  })

  it('um cupão inválido diz porquê: agendado, esgotado ou expirado', async () => {
    const future = new Date(Date.now() + 86_400_000 * 10).toISOString()
    stubApi({
      'GET /api/v1/coupons/': () =>
        json(
          200,
          page([
            coupon({ id: 1, code: 'FUTURO', is_valid: false, valid_from: future }),
            coupon({ id: 2, code: 'CHEIO', is_valid: false, times_used: 100, max_uses: 100 }),
            coupon({ id: 3, code: 'VELHO', is_valid: false, valid_to: '2026-01-01T00:00:00Z' }),
          ]),
        ),
    })
    const wrapper = mount(GestaoCuponsView)
    await flushPromises()
    const rows = wrapper.findAll('tbody tr').map((r) => r.text())
    expect(rows[0]).toContain('Agendado')
    expect(rows[1]).toContain('Esgotado')
    expect(rows[2]).toContain('Expirado')
  })

  it('sem cupões mostra o estado vazio', async () => {
    stubApi({ 'GET /api/v1/coupons/': () => json(200, page([])) })
    const wrapper = mount(GestaoCuponsView)
    await flushPromises()
    expect(wrapper.text()).toContain('Ainda não há cupões')
  })

  it('a API em baixo mostra o estado de erro, e "Tentar novamente" volta a pedir', async () => {
    let fail = true
    const calls = stubApi({
      'GET /api/v1/coupons/': () => (fail ? json(503, { detail: 'Service Unavailable' }) : json(200, page([coupon()]))),
    })
    const wrapper = mount(GestaoCuponsView)
    await flushPromises()
    expect(wrapper.text()).toContain('Não foi possível carregar os cupões')

    fail = false
    await wrapper.findAll('button').find((b) => b.text() === 'Tentar novamente')!.trigger('click')
    await flushPromises()
    expect(calls.filter((c) => c.method === 'GET')).toHaveLength(2)
    expect(wrapper.find('tbody').text()).toContain('BEMVINDO10')
  })

  it('um 400 da API mostra cada erro ao lado do seu campo e mantém o que foi escrito', async () => {
    stubApi({
      'GET /api/v1/coupons/': () => json(200, page([])),
      'POST /api/v1/coupons/': () =>
        json(400, {
          status: 400,
          title: 'Bad Request',
          detail: 'One or more validation errors occurred.',
          code: ['A coupon with this code already exists.'],
          valid_to: ['valid_to must be after valid_from.'],
        }),
    })
    const wrapper = mount(GestaoCuponsView)
    await flushPromises()
    await fillForm(wrapper)
    await wrapper.find('form.form').trigger('submit')
    await flushPromises()

    expect(wrapper.find('#cp-code-err').text()).toBe('A coupon with this code already exists.')
    expect(wrapper.find('#cp-code').attributes('aria-invalid')).toBe('true')
    expect(wrapper.find('#cp-to-err').text()).toBe('valid_to must be after valid_from.')
    expect(wrapper.find('#cp-discount-err').exists()).toBe(false)
    expect((wrapper.find('#cp-code').element as HTMLInputElement).value).toBe('natal25')
  })

  it('criar com sucesso envia as datas em ISO, volta a carregar a lista e limpa o formulário', async () => {
    let created = false
    const calls = stubApi({
      'GET /api/v1/coupons/': () =>
        json(200, page(created ? [coupon({ id: 9, code: 'NATAL25', discount_percent: 25 })] : [])),
      'POST /api/v1/coupons/': () => {
        created = true
        return json(201, coupon({ id: 9, code: 'NATAL25', discount_percent: 25 }))
      },
    })
    const wrapper = mount(GestaoCuponsView)
    await flushPromises()
    await fillForm(wrapper)
    await wrapper.find('form.form').trigger('submit')
    await flushPromises()

    const post = calls.find((c) => c.method === 'POST')!
    expect(post.body).toMatchObject({ code: 'natal25', discount_percent: 25, max_uses: 50 })
    expect((post.body as { valid_from: string }).valid_from).toBe(new Date('2026-12-01T00:00').toISOString())
    expect(wrapper.find('tbody').text()).toContain('NATAL25')
    expect((wrapper.find('#cp-code').element as HTMLInputElement).value).toBe('')
    expect(wrapper.text()).toContain('Cupão NATAL25 criado.')
  })

  it('desativar envia PATCH is_active=false só para esse cupão e atualiza a linha', async () => {
    const calls = stubApi({
      'GET /api/v1/coupons/': () => json(200, page([coupon({ id: 3 })])),
      'PATCH /api/v1/coupons/3/': () => json(200, coupon({ id: 3, is_active: false, is_valid: false })),
    })
    const wrapper = mount(GestaoCuponsView)
    await flushPromises()
    await wrapper.findAll('tbody button').find((b) => b.text() === 'Desativar')!.trigger('click')
    await flushPromises()

    expect(calls.find((c) => c.method === 'PATCH')).toMatchObject({
      path: '/api/v1/coupons/3/',
      body: { is_active: false },
    })
    expect(wrapper.find('tbody tr').text()).toContain('Inativo')
    expect(wrapper.find('tbody tr').text()).toContain('Ativar')
  })

  it('destacar um cupão envia PATCH is_featured=true, retira destaque do anterior e atualiza a barra', async () => {
    const calls = stubApi({
      'GET /api/v1/coupons/': () =>
        json(
          200,
          page([
            coupon({ id: 1, code: 'BEMVINDO10', discount_percent: 10, is_featured: true }),
            coupon({ id: 2, code: 'PROMO20', discount_percent: 20, is_featured: false }),
          ]),
        ),
      'PATCH /api/v1/coupons/2/': () =>
        json(200, coupon({ id: 2, code: 'PROMO20', discount_percent: 20, is_featured: true })),
    })
    const wrapper = mount(GestaoCuponsView)
    await flushPromises()

    const rows = wrapper.findAll('tbody tr')
    await rows[1]!.findAll('button').find((b) => b.text() === 'Destacar')!.trigger('click')
    await flushPromises()

    expect(calls.find((c) => c.method === 'PATCH')).toMatchObject({
      path: '/api/v1/coupons/2/',
      body: { is_featured: true },
    })
    expect(wrapper.findAll('tbody tr')[0]!.text()).toContain('Destacar')
    expect(wrapper.findAll('tbody tr')[1]!.text()).toContain('Em destaque')
    expect(useFeaturedCoupon().coupon).toEqual({ code: 'PROMO20', discount_percent: 20 })
  })

  it('remover destaque limpa is_featured e limpa a barra de anúncio', async () => {
    stubApi({
      'GET /api/v1/coupons/': () =>
        json(200, page([coupon({ id: 1, code: 'BEMVINDO10', is_featured: true })])),
      'PATCH /api/v1/coupons/1/': () =>
        json(200, coupon({ id: 1, code: 'BEMVINDO10', is_featured: false })),
    })
    useFeaturedCoupon().set({ code: 'BEMVINDO10', discount_percent: 10 })
    const wrapper = mount(GestaoCuponsView)
    await flushPromises()

    await wrapper.findAll('tbody button').find((b) => b.text() === 'Em destaque')!.trigger('click')
    await flushPromises()

    expect(wrapper.find('tbody tr').text()).toContain('Destacar')
    expect(useFeaturedCoupon().coupon).toBeNull()
  })

  it('a pesquisa vai para o URL (?search=) e é enviada à API', async () => {
    route.query = { search: 'natal' }
    const calls = stubApi({ 'GET /api/v1/coupons/': () => json(200, page([])) })
    mount(GestaoCuponsView)
    await flushPromises()
    expect(calls[0]!.path).toBe('/api/v1/coupons/?search=natal')
  })

  it('um 403 ao criar cupão mostra a recusa sem limpar o formulário nem alterar a lista', async () => {
    stubApi({
      'GET /api/v1/coupons/': () => json(200, page([coupon({ id: 1, code: 'BEMVINDO10' })])),
      'POST /api/v1/coupons/': () =>
        json(403, {
          status: 403,
          title: 'Forbidden',
          detail: 'Apenas gestores podem criar cupões.',
        }),
    })
    const wrapper = mount(GestaoCuponsView)
    await flushPromises()
    await fillForm(wrapper)
    await wrapper.find('form.form').trigger('submit')
    await flushPromises()

    expect(wrapper.text()).toContain('Apenas gestores podem criar cupões.')
    expect((wrapper.find('#cp-code').element as HTMLInputElement).value).toBe('natal25')
    expect(wrapper.findAll('tbody tr')).toHaveLength(1)
  })

  it('um 409 ao alterar estado de um cupão mostra o conflito e preserva o estado anterior na tabela', async () => {
    stubApi({
      'GET /api/v1/coupons/': () => json(200, page([coupon({ id: 4, code: 'ATIVO10', is_active: true })])),
      'PATCH /api/v1/coupons/4/': () =>
        json(409, {
          status: 409,
          title: 'Conflict',
          detail: 'Cupão em utilização concorrente.',
        }),
    })
    const wrapper = mount(GestaoCuponsView)
    await flushPromises()

    await wrapper.findAll('tbody button').find((b) => b.text() === 'Desativar')!.trigger('click')
    await flushPromises()

    expect(wrapper.text()).toContain('Cupão em utilização concorrente.')
    expect(wrapper.find('tbody tr').text()).toContain('Válido')
    expect(wrapper.find('tbody tr').text()).toContain('Desativar')
  })

  it('um 403 no carregamento inicial mostra o estado de erro e permite Retry após recuperar permissão', async () => {
    let denied = true
    const calls = stubApi({
      'GET /api/v1/coupons/': () =>
        denied
          ? json(403, { status: 403, title: 'Forbidden', detail: 'Permissão de gestor necessária.' })
          : json(200, page([coupon({ id: 7, code: 'RECOVER10' })])),
    })
    const wrapper = mount(GestaoCuponsView)
    await flushPromises()

    expect(wrapper.text()).toContain('Não foi possível carregar os cupões')
    expect(wrapper.text()).toContain('Permissão de gestor necessária.')

    denied = false
    await wrapper.findAll('button').find((b) => b.text() === 'Tentar novamente')!.trigger('click')
    await flushPromises()

    expect(calls.filter((c) => c.method === 'GET')).toHaveLength(2)
    expect(wrapper.find('tbody').text()).toContain('RECOVER10')
  })
})
