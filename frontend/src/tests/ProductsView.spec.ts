import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest'
import { enableAutoUnmount, flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { reactive } from 'vue'
import type { Product } from '@/types'

type Query = Record<string, string>
const route = reactive<{ query: Query; hash: string }>({ query: {}, hash: '' })
const replaceMock = vi.fn<(to: { query?: Query; hash?: string }) => void>((to) => {
  route.query = to.query ?? {}
  route.hash = to.hash ?? ''
})
const pushMock = vi.fn<(to: unknown) => void>()

vi.mock('vue-router', () => ({
  useRoute: () => route,
  useRouter: () => ({ replace: replaceMock, push: pushMock }),
  RouterLink: { props: ['to'], template: '<a><slot /></a>' },
}))

const getMock = vi.fn<(path: string, query?: Record<string, unknown>) => Promise<unknown>>()
vi.mock('@/api/client', async (importOriginal) => {
  const actual = await importOriginal<typeof import('@/api/client')>()
  return { ...actual, get: (path: string, query?: Record<string, unknown>) => getMock(path, query) }
})

import ProductsView from '@/views/ProductsView.vue'
import { ApiError } from '@/api/client'
import { EDITORIAL, isPlaceholder } from '@/content/editorial'
import { forgetProducts, recallProduct } from '@/utils/pageMorph'

function product(id: number, overrides: Partial<Product> = {}): Product {
  return {
    id,
    name: `Peça ${id}`,
    sku: `ISL-${id}`,
    category: 1,
    category_name: 'T-Shirts',
    price: '30.00',
    stock: 20,
    is_active: true,
    created_at: '2026-01-01T10:00:00Z',
    updated_at: '2026-01-01T10:00:00Z',
    image_url: null,
    image_webp_url: null,
    image_thumb_url: null,
    ...overrides,
  }
}

const page = (results: Product[], count = results.length) => ({
  count,
  next: count > results.length ? 'next-url' : null,
  previous: null,
  results,
})
const many = (n: number) => Array.from({ length: n }, (_, i) => product(i + 1))

/** O pedido do catálogo leva sempre a chave `search`; o do varão e o das categorias não. */
const isCatalog = (query?: Record<string, unknown>) => !!query && 'search' in query

function respond(catalog: () => Promise<unknown>) {
  getMock.mockImplementation((path, query) => {
    if (path.includes('/categories/')) return Promise.resolve(page([]))
    return isCatalog(query) ? catalog() : Promise.resolve(page(many(3)))
  })
}

const catalogCalls = () => getMock.mock.calls.filter(([, query]) => isCatalog(query))

describe('ProductsView (catálogo)', () => {
  enableAutoUnmount(afterEach)

  beforeEach(() => {
    setActivePinia(createPinia())
    route.query = {}
    route.hash = ''
    getMock.mockReset()
    replaceMock.mockClear()
    pushMock.mockClear()
    forgetProducts()
  })

  it('estado loading: mostra skeletons enquanto a API não responde', () => {
    respond(() => new Promise(() => {}))
    const wrapper = mount(ProductsView)
    expect(wrapper.find('.catalog__results').attributes('aria-busy')).toBe('true')
    expect(wrapper.findAll('.catalog__results .sk').length).toBe(8)
    expect(wrapper.find('.card').exists()).toBe(false)
  })

  it('estado erro: mensagem da API e botão para tentar outra vez', async () => {
    respond(() => Promise.reject(new ApiError(503, { status: 503, detail: 'Serviço indisponível.' })))
    const wrapper = mount(ProductsView)
    await flushPromises()
    expect(wrapper.text()).toContain('Não foi possível carregar o catálogo')
    expect(wrapper.text()).toContain('Serviço indisponível.')

    const before = catalogCalls().length
    const retry = wrapper.findAll('button').find((b) => b.text() === 'Tentar novamente')!
    await retry.trigger('click')
    expect(catalogCalls().length).toBe(before + 1)
  })

  it('estado vazio: "Nada encontrado" e limpar filtros repõe o URL', async () => {
    route.query = { search: 'zzz' }
    respond(() => Promise.resolve(page([])))
    const wrapper = mount(ProductsView)
    await flushPromises()
    expect(wrapper.text()).toContain('Nada encontrado')

    const clear = wrapper.findAll('button.btn').find((b) => b.text() === 'Limpar filtros')!
    await clear.trigger('click')
    expect(replaceMock).toHaveBeenLastCalledWith({ query: {}, hash: '#catalogo' })
  })

  it('estado dados: um card por produto e a contagem total', async () => {
    respond(() => Promise.resolve(page(many(4), 44)))
    const wrapper = mount(ProductsView)
    await flushPromises()
    expect(wrapper.findAll('.grid .card')).toHaveLength(4)
    expect(wrapper.find('.catalog__meta').text()).toContain('44 artigos')
    expect(wrapper.find('.catalog__meta').text()).toContain('Página 1 de 3')
  })

  it('os filtros vêm do URL e vão tal e qual para a API', async () => {
    route.query = { search: 'tee', category: '2', ordering: '-price', in_stock: 'true', page: '3' }
    respond(() => Promise.resolve(page(many(2), 60)))
    mount(ProductsView)
    await flushPromises()
    expect(catalogCalls()[0]).toEqual([
      '/api/v1/products/',
      { search: 'tee', category: 2, ordering: '-price', in_stock: 'true', page: 3 },
    ])
  })

  it('um link direto com filtros abre no catálogo (acrescenta #catalogo sem tocar na query)', async () => {
    route.query = { search: 'tee' }
    respond(() => Promise.resolve(page(many(2))))
    mount(ProductsView)
    await flushPromises()
    expect(replaceMock).toHaveBeenCalledWith({ query: { search: 'tee' }, hash: '#catalogo' })
  })

  it('sem filtros a primeira página é editorial: dois destaques e o interlúdio da marca', async () => {
    respond(() => Promise.resolve(page(many(20), 40)))
    const wrapper = mount(ProductsView)
    await flushPromises()
    expect(wrapper.findAll('.tile--feature')).toHaveLength(2)
    expect(wrapper.findAll('.card.is-feature')).toHaveLength(2)
    expect(wrapper.findAll('.tile--end')).toHaveLength(1)
    expect(wrapper.find('.tile--interlude').text()).toContain(EDITORIAL.interlude)
    // Todos os produtos continuam lá: o interlúdio é texto, não um produto inventado.
    expect(wrapper.findAll('.grid .card')).toHaveLength(20)
  })

  it('com filtros a grelha é regular: sem destaques nem interlúdio', async () => {
    route.query = { category: '2' }
    route.hash = '#catalogo'
    respond(() => Promise.resolve(page(many(20), 40)))
    const wrapper = mount(ProductsView)
    await flushPromises()
    expect(wrapper.find('.tile--feature').exists()).toBe(false)
    expect(wrapper.find('.tile--interlude').exists()).toBe(false)
    expect(wrapper.findAll('.grid .card')).toHaveLength(20)
  })

  it('o texto editorial por escrever é um placeholder assumido, nunca conteúdo inventado', () => {
    expect(isPlaceholder(EDITORIAL.interlude)).toBe(true)
    expect(isPlaceholder(EDITORIAL.interludeNote)).toBe(true)
    expect(isPlaceholder('Texto real da marca')).toBe(false)
  })

  it('clicar num card navega para o detalhe e guarda o produto para abrir sem skeleton', async () => {
    respond(() => Promise.resolve(page(many(3))))
    const wrapper = mount(ProductsView)
    await flushPromises()
    await wrapper.findAll('.grid .card')[1]!.trigger('click')
    expect(pushMock).toHaveBeenCalledWith({ name: 'product', params: { id: '2' } })
    expect(recallProduct(2)?.name).toBe('Peça 2')
  })

  it('a pesquisa escreve ?search= no URL com debounce de 300 ms', async () => {
    vi.useFakeTimers()
    try {
      respond(() => Promise.resolve(page(many(2))))
      const wrapper = mount(ProductsView)
      await flushPromises()
      await wrapper.find('#catalog-search').setValue('  hoodie ')
      expect(replaceMock).not.toHaveBeenCalled()
      await vi.advanceTimersByTimeAsync(300)
      expect(replaceMock).toHaveBeenLastCalledWith({ query: { search: 'hoodie' }, hash: '' })
    } finally {
      vi.useRealTimers()
    }
  })
})
