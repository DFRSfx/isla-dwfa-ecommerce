import { describe, it, expect, vi, beforeEach } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import type { Product } from '@/types'

const pushMock = vi.fn<(...args: unknown[]) => unknown>()
vi.mock('vue-router', () => ({
  useRouter: () => ({ push: pushMock }),
  RouterLink: { template: '<a><slot /></a>' },
}))

const postMock = vi.fn<(path: string, body?: unknown) => Promise<unknown>>()
vi.mock('@/api/client', async (importOriginal) => {
  const actual = await importOriginal<typeof import('@/api/client')>()
  return {
    ...actual,
    get: vi.fn<(path: string) => Promise<unknown>>((path: string) => {
      const match = path.match(/products\/(\d+)/)
      if (match) return Promise.resolve(product({ id: Number(match[1]) }))
      // Product list (recommendations): one product that may be in the bag, one that is not.
      return Promise.resolve({
        count: 2,
        next: null,
        previous: null,
        results: [product({ id: 1 }), product({ id: 2, name: 'Hoodie', category: 2 })],
      })
    }),
    post: (path: string, body?: unknown) => postMock(path, body),
  }
})

import NewOrderView from '@/views/NewOrderView.vue'
import { ApiError } from '@/api/client'
import { useCartStore } from '@/stores/cart'
import { useToastStore } from '@/stores/toast'

const STUBS = { global: { stubs: { Teleport: true, transition: false } } }

function product(overrides: Partial<Product> = {}): Product {
  return {
    id: 1,
    name: 'Tee',
    sku: 'ISL-001',
    category: 1,
    category_name: 'T-Shirts',
    price: '30.00',
    stock: 20,
    is_active: true,
    created_at: '2026-11-01T10:00:00Z',
    updated_at: '2026-11-01T10:00:00Z',
    image_url: null,
    image_webp_url: null,
    image_thumb_url: null,
    ...overrides,
  }
}

async function fillForm(wrapper: ReturnType<typeof mount>) {
  await wrapper.find('#co-address').setValue('Rua das Flores, 12')
  await wrapper.find('#co-postal').setValue('4000-123')
  await wrapper.find('#co-city').setValue('Porto')
  await wrapper.find('#co-phone').setValue('912345678')
}

describe('NewOrderView', () => {
  beforeEach(() => {
    window.localStorage.clear()
    setActivePinia(createPinia())
    pushMock.mockClear()
    postMock.mockReset()
  })

  it('mostra o estado vazio sem carrinho', async () => {
    const wrapper = mount(NewOrderView)
    await flushPromises()
    expect(wrapper.text()).toContain('O teu saco está vazio')
    expect(wrapper.find('form').exists()).toBe(false)
  })

  it('junta tamanhos do mesmo produto numa só linha e limpa o carrinho', async () => {
    const cart = useCartStore()
    cart.addItem(product(), 'M', 1)
    cart.addItem(product(), 'L', 2)
    postMock.mockResolvedValue({ id: 99 })

    const wrapper = mount(NewOrderView)
    await flushPromises()
    await fillForm(wrapper)
    await wrapper.find('form').trigger('submit')
    await flushPromises()

    const [path, body] = postMock.mock.calls[0]!
    expect(path).toBe('/api/v1/orders/')
    expect((body as { items: unknown }).items).toEqual([{ product: 1, quantity: 3 }])
    expect((body as { shipping_address: string }).shipping_address).toContain('Tamanhos: Tee (M) ×1; Tee (L) ×2')
    expect(cart.isEmpty).toBe(true)
    expect(pushMock).toHaveBeenCalledWith({ name: 'orders' })
  })

  it('mostra o erro de stock da API ao lado da quantidade da linha certa', async () => {
    const cart = useCartStore()
    cart.addItem(product(), 'M', 1)
    cart.addItem(product({ id: 2, name: 'Hoodie' }), 'L', 5)
    postMock.mockRejectedValue(
      new ApiError(400, {
        type: 'about:blank',
        title: 'Bad Request',
        status: 400,
        detail: 'One or more validation errors occurred.',
        // Real DRF shape: only the failing position, keyed by index.
        items: { '1': { quantity: ['Only 3 in stock.'] } },
      }),
    )

    const wrapper = mount(NewOrderView, STUBS)
    await flushPromises()
    await fillForm(wrapper)
    await wrapper.find('form').trigger('submit')
    await flushPromises()

    const lines = wrapper.findAll('li.item')
    expect(lines[0]!.find('.field__error').exists()).toBe(false)
    const lineError = lines[1]!.find('.field__error')
    expect(lineError.text()).toBe('Only 3 in stock.')
    expect(pushMock).not.toHaveBeenCalled()
    expect(cart.items).toHaveLength(2)
  })

  it('bloqueia submissão dupla', async () => {
    const cart = useCartStore()
    cart.addItem(product(), 'M', 1)
    let resolve!: (v: unknown) => void
    postMock.mockImplementation(() => new Promise((r) => (resolve = r)))

    const wrapper = mount(NewOrderView)
    await flushPromises()
    await fillForm(wrapper)
    await wrapper.find('form').trigger('submit')
    await wrapper.find('form').trigger('submit')
    expect(postMock).toHaveBeenCalledTimes(1)
    expect(wrapper.text()).toContain('A processar encomenda')
    resolve({ id: 1 })
    await flushPromises()
  })

  it('aplica o cupão e mostra a linha de desconto', async () => {
    const cart = useCartStore()
    cart.addItem(product(), 'M', 1)
    postMock.mockResolvedValue({ valid: true, id: 7, code: 'BEMVINDO10', discount_percent: 10 })

    const wrapper = mount(NewOrderView)
    await flushPromises()
    await wrapper.find('#co-coupon').setValue('bemvindo10')
    await wrapper.find('#co-coupon').trigger('keydown', { key: 'Enter' })
    await flushPromises()

    expect(postMock).toHaveBeenCalledWith('/api/v1/coupons/validate/', { code: 'BEMVINDO10' })
    const discount = wrapper.find('.totals__row--discount')
    expect(discount.text()).toContain('Cupão BEMVINDO10 (−10%)')
    expect(discount.text()).toContain('3,00')
  })

  it('pede confirmação antes de remover um artigo e cancelar mantém-no', async () => {
    const cart = useCartStore()
    cart.addItem(product(), 'M', 2)

    const wrapper = mount(NewOrderView, STUBS)
    await flushPromises()
    await wrapper.find('button[aria-label="Remover Tee, tamanho M"]').trigger('click')

    const dialog = wrapper.find('[role="alertdialog"]')
    expect(dialog.exists()).toBe(true)
    expect(dialog.text()).toContain('Remover artigo do saco')
    expect(dialog.text()).toContain('Tamanho M · Qtd. 2')
    expect(cart.items).toHaveLength(1)

    const cancel = dialog.findAll('button').find((b) => b.text() === 'Cancelar')!
    await cancel.trigger('click')
    expect(wrapper.find('[role="alertdialog"]').exists()).toBe(false)
    expect(cart.items).toHaveLength(1)
  })

  it('confirmar remove o artigo e oferece anular num toast', async () => {
    const cart = useCartStore()
    const toasts = useToastStore()
    cart.addItem(product(), 'M', 2)

    const wrapper = mount(NewOrderView, STUBS)
    await flushPromises()
    await wrapper.find('button[aria-label="Remover Tee, tamanho M"]').trigger('click')
    const confirm = wrapper
      .findAll('[role="alertdialog"] button')
      .find((b) => b.text() === 'Remover artigo')!
    await confirm.trigger('click')

    expect(cart.isEmpty).toBe(true)
    expect(toasts.toasts[0]?.title).toBe('Artigo removido')
    toasts.toasts[0]!.action!.run()
    expect(cart.items[0]?.quantity).toBe(2)
  })

  it('"Completa a tua compra" recomenda só produtos que não estão no saco', async () => {
    const cart = useCartStore()
    cart.addItem(product(), 'M', 1)

    const wrapper = mount(NewOrderView, STUBS)
    await flushPromises()

    const section = wrapper.find('section[aria-labelledby="cyo-title"]')
    expect(section.text()).toContain('Completa a tua compra')
    expect(section.text()).toContain('Hoodie')
    expect(section.findAll('.cyo__card')).toHaveLength(1)
  })
})
