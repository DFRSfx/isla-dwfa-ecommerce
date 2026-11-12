import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest'
import { mount, flushPromises, enableAutoUnmount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { reactive } from 'vue'
import type { Product } from '@/types'

const pushMock = vi.fn<(...args: unknown[]) => unknown>()
const route = reactive({ name: 'products', fullPath: '/products' })
vi.mock('vue-router', () => ({
  useRoute: () => route,
  useRouter: () => ({ push: pushMock }),
  RouterLink: { props: ['to'], template: '<a><slot /></a>' },
}))

import CartDrawer from '@/components/CartDrawer.vue'
import { useCartStore } from '@/stores/cart'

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

/** Teleport is rendered inline so the drawer content is inside the wrapper. */
function mountDrawer() {
  return mount(CartDrawer, { global: { stubs: { Teleport: true } } })
}

// Unmount between tests so open overlays don't leak key listeners into the next one.
enableAutoUnmount(afterEach)

describe('CartDrawer', () => {
  beforeEach(() => {
    window.localStorage.clear()
    setActivePinia(createPinia())
    pushMock.mockClear()
  })

  it('não renderiza nada enquanto o saco está fechado', () => {
    const wrapper = mountDrawer()
    expect(wrapper.find('[role="dialog"]').exists()).toBe(false)
  })

  it('mostra o estado vazio quando o saco não tem artigos', async () => {
    const cart = useCartStore()
    cart.open()
    const wrapper = mountDrawer()
    await flushPromises()
    expect(wrapper.text()).toContain('O teu saco está vazio')
    expect(wrapper.find('[role="progressbar"]').exists()).toBe(false)
  })

  it('mostra o que falta para envio gratuito e muda ao atingir 75 €', async () => {
    const cart = useCartStore()
    cart.addItem(product(), 'M', 1)
    cart.open()
    const wrapper = mountDrawer()
    await flushPromises()
    expect(wrapper.text()).toMatch(/Faltam\s*45,00\s*€/)

    cart.updateQuantity(0, 3)
    await flushPromises()
    expect(wrapper.text()).toContain('Tens envio gratuito')
    expect(wrapper.find('[role="progressbar"]').attributes('aria-valuenow')).toBe('100')
  })

  it('o stepper altera a quantidade no store', async () => {
    const cart = useCartStore()
    cart.addItem(product(), 'M', 1)
    cart.open()
    const wrapper = mountDrawer()
    await flushPromises()

    await wrapper.find('button[aria-label="Aumentar quantidade"]').trigger('click')
    expect(cart.items[0]!.quantity).toBe(2)
  })

  it('"Remover" pede confirmação; confirmar apaga a linha', async () => {
    const cart = useCartStore()
    cart.addItem(product(), 'M', 2)
    cart.open()
    const wrapper = mountDrawer()
    await flushPromises()

    await wrapper.find('.line__remove').trigger('click')
    const dialog = wrapper.find('[role="alertdialog"]')
    expect(dialog.text()).toContain('Remover artigo do saco')
    expect(dialog.text()).toContain('Tamanho M · Qtd. 2')
    expect(cart.items).toHaveLength(1)

    const confirm = dialog.findAll('button').find((b) => b.text() === 'Remover artigo')!
    await confirm.trigger('click')
    expect(cart.isEmpty).toBe(true)
    expect(cart.isOpen).toBe(true)
  })

  it('Esc com o diálogo aberto fecha só o diálogo, não o saco', async () => {
    const cart = useCartStore()
    cart.addItem(product(), 'M', 1)
    cart.open()
    const wrapper = mountDrawer()
    await flushPromises()

    await wrapper.find('.line__remove').trigger('click')
    await flushPromises()
    document.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape' }))
    await flushPromises()

    expect(wrapper.find('[role="alertdialog"]').exists()).toBe(false)
    expect(cart.isOpen).toBe(true)
    expect(cart.items).toHaveLength(1)
  })

  it('"Finalizar encomenda" fecha o saco e navega para o checkout', async () => {
    const cart = useCartStore()
    cart.addItem(product(), 'M', 1)
    cart.open()
    const wrapper = mountDrawer()
    await flushPromises()

    const checkout = wrapper.findAll('button').find((b) => b.text().includes('Finalizar encomenda'))!
    await checkout.trigger('click')
    expect(cart.isOpen).toBe(false)
    expect(pushMock).toHaveBeenCalledWith({ name: 'new-order' })
  })

  it('Esc fecha o saco', async () => {
    const cart = useCartStore()
    cart.open()
    mountDrawer()
    await flushPromises()
    document.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape' }))
    expect(cart.isOpen).toBe(false)
  })
})
