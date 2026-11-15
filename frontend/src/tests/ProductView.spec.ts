import { describe, it, expect, vi, beforeEach } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'

vi.mock('vue-router', () => ({
  useRouter: () => ({ push: vi.fn<(...args: unknown[]) => unknown>() }),
  RouterLink: { props: ['to'], template: '<a><slot /></a>' },
}))

const getMock = vi.fn<(path: string, query?: unknown) => Promise<unknown>>()
vi.mock('@/api/client', async (importOriginal) => {
  const actual = await importOriginal<typeof import('@/api/client')>()
  return { ...actual, get: (path: string, query?: unknown) => getMock(path, query) }
})

import ProductView from '@/views/ProductView.vue'
import { ApiError } from '@/api/client'
import { forgetProducts, rememberProduct } from '@/utils/pageMorph'
import type { Product } from '@/types'

const emptyReviews = { count: 0, next: null, previous: null, results: [] }

describe('ProductView (detalhe por rota)', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    getMock.mockReset()
    forgetProducts()
  })

  const shirt: Product = {
    id: 7,
    name: 'Linen Shirt',
    sku: 'SKU-00007',
    category: 1,
    category_name: 'Shirts',
    price: '49.90',
    stock: 12,
    is_active: true,
    created_at: '2026-11-01T10:00:00Z',
    updated_at: '2026-11-01T10:00:00Z',
    image_url: null,
    image_webp_url: null,
    image_thumb_url: null,
  }

  it('enquanto carrega mostra o skeleton (loading) e não conteúdo', () => {
    getMock.mockReturnValue(new Promise(() => {}))
    const wrapper = mount(ProductView, { props: { id: '7' } })
    expect(wrapper.find('[aria-busy="true"]').exists()).toBe(true)
    expect(wrapper.find('h1').exists()).toBe(false)
  })

  it('vindo de um card abre já com nome e preço, antes de a API responder', () => {
    rememberProduct(shirt)
    getMock.mockReturnValue(new Promise(() => {}))
    const wrapper = mount(ProductView, { props: { id: '7' } })
    expect(wrapper.find('h1').text()).toBe('Linen Shirt')
    expect(wrapper.text()).toContain('49,90')
    expect(wrapper.find('[aria-busy="true"]').exists()).toBe(false)
  })

  it('o 404 da API ganha à pré-visualização do card (o produto pode ter sido removido)', async () => {
    rememberProduct(shirt)
    getMock.mockImplementation((path) =>
      path.startsWith('/api/v1/products/')
        ? Promise.reject(new ApiError(404, { status: 404, detail: 'Not found.' }))
        : Promise.resolve(emptyReviews),
    )
    const wrapper = mount(ProductView, { props: { id: '7' } })
    await flushPromises()
    expect(wrapper.text()).toContain('Artigo não encontrado')
    expect(wrapper.find('h1').exists()).toBe(false)
  })

  it('escapa o nome e a descrição do produto', async () => {
    getMock.mockImplementation((path) =>
      path.startsWith('/api/v1/products/')
        ? Promise.resolve({ ...shirt, name: '<i>Shirt</i>', description: '<b>bold</b>' })
        : Promise.resolve(emptyReviews),
    )
    const wrapper = mount(ProductView, { props: { id: '7' } })
    await flushPromises()
    expect(wrapper.find('h1').text()).toBe('<i>Shirt</i>')
    expect(wrapper.find('h1 i').exists()).toBe(false)
    expect(wrapper.find('.prose').text()).toBe('<b>bold</b>')
    expect(wrapper.find('.prose b').exists()).toBe(false)
  })

  it('sem descrição nem attributes diz que não há descrição, em vez de inventar uma', async () => {
    getMock.mockImplementation((path) =>
      path.startsWith('/api/v1/products/') ? Promise.resolve(shirt) : Promise.resolve(emptyReviews),
    )
    const wrapper = mount(ProductView, { props: { id: '7' } })
    await flushPromises()
    expect(wrapper.text()).toContain('Este artigo ainda não tem descrição.')
    expect(wrapper.text()).not.toContain('Corte oversized')
  })

  it('a galeria é um tablist: clicar ou usar as setas muda a vista selecionada', async () => {
    getMock.mockImplementation((path) =>
      path.startsWith('/api/v1/products/') ? Promise.resolve(shirt) : Promise.resolve(emptyReviews),
    )
    const wrapper = mount(ProductView, { props: { id: '7' }, global: { stubs: { transition: false } } })
    await flushPromises()
    const tabs = wrapper.findAll('[role="tab"]')
    expect(tabs.map((t) => t.attributes('aria-selected'))).toEqual(['true', 'false', 'false'])
    expect(tabs.map((t) => t.attributes('tabindex'))).toEqual(['0', '-1', '-1'])

    await tabs[0]!.trigger('keydown', { key: 'ArrowRight' })
    expect(tabs[1]!.attributes('aria-selected')).toBe('true')
    await tabs[1]!.trigger('keydown', { key: 'End' })
    expect(tabs[2]!.attributes('aria-selected')).toBe('true')
    await tabs[2]!.trigger('keydown', { key: 'ArrowRight' })
    expect(tabs[0]!.attributes('aria-selected')).toBe('true')
    await tabs[1]!.trigger('click')
    expect(wrapper.find('[role="tabpanel"]').attributes('aria-label')).toBe('Linen Shirt: Costas')
  })

  it('tamanho e "Adicionar ao saco" respondem de imediato (sem esperar por animações)', async () => {
    getMock.mockImplementation((path) =>
      path.startsWith('/api/v1/products/') ? Promise.resolve(shirt) : Promise.resolve(emptyReviews),
    )
    const { useCartStore } = await import('@/stores/cart')
    const cart = useCartStore()
    const wrapper = mount(ProductView, { props: { id: '7' } })
    await flushPromises()

    await wrapper.find('input[type="radio"][value="XL"]').setValue(true)
    const add = wrapper.findAll('button').find((b) => b.text() === 'Adicionar ao saco')!
    await add.trigger('click')

    expect(cart.items).toHaveLength(1)
    expect(cart.items[0]).toMatchObject({ size: 'XL', quantity: 1 })
    expect(add.text()).toContain('Adicionado')
  })

  it('/products/99999 mostra o 404 da API como estado de erro, não um ecrã em branco', async () => {
    getMock.mockImplementation((path) =>
      path.startsWith('/api/v1/products/')
        ? Promise.reject(new ApiError(404, { status: 404, detail: 'No Product matches the given query.' }))
        : Promise.resolve(emptyReviews),
    )

    const wrapper = mount(ProductView, { props: { id: '99999' } })
    await flushPromises()

    expect(getMock).toHaveBeenCalledWith('/api/v1/products/99999/', undefined)
    expect(wrapper.text()).toContain('Artigo não encontrado')
  })

  it('mostra os attributes (JSONB) num <dl> com um par <dt>/<dd> por chave', async () => {
    getMock.mockImplementation((path) =>
      path.startsWith('/api/v1/products/')
        ? Promise.resolve({
            id: 7,
            name: 'Linen Shirt',
            sku: 'SKU-00007',
            category: 1,
            category_name: 'Shirts',
            price: '49.90',
            stock: 12,
            is_active: true,
            attributes: { material: 'linho', cor: 'cru' },
            created_at: '2026-11-01T10:00:00Z',
            updated_at: '2026-11-01T10:00:00Z',
          })
        : Promise.resolve(emptyReviews),
    )

    const wrapper = mount(ProductView, { props: { id: '7' } })
    await flushPromises()

    const dl = wrapper.find('dl.attrs')
    expect(dl.exists()).toBe(true)
    expect(dl.findAll('dt').map((d) => d.text().toLowerCase())).toEqual(
      expect.arrayContaining(['material', 'cor']),
    )
    expect(dl.text()).toContain('linho')
  })
})
