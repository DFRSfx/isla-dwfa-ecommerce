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

const emptyReviews = { count: 0, next: null, previous: null, results: [] }

describe('ProductView (detalhe por rota)', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    getMock.mockReset()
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
