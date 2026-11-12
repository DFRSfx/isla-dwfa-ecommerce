import { describe, it, expect, beforeEach } from 'vitest'
import { mount } from '@vue/test-utils'
import { nextTick } from 'vue'
import { createPinia, setActivePinia } from 'pinia'
import { useBagActions } from '@/composables/useBagActions'
import { useCartStore } from '@/stores/cart'
import { useToastStore, MAX_TOASTS } from '@/stores/toast'
import ToastHost from '@/components/ToastHost.vue'
import type { Product } from '@/types'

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

describe('toast store', () => {
  beforeEach(() => setActivePinia(createPinia()))

  it('mantém no máximo MAX_TOASTS, descartando os mais antigos', () => {
    const store = useToastStore()
    for (let i = 0; i < MAX_TOASTS + 2; i++) store.show({ title: `t${i}` })
    expect(store.toasts).toHaveLength(MAX_TOASTS)
    expect(store.toasts[0]!.title).toBe('t2')
  })

  it('dismiss remove apenas o toast indicado', () => {
    const store = useToastStore()
    const a = store.show({ title: 'a' })
    store.show({ title: 'b' })
    store.dismiss(a)
    expect(store.toasts.map((t) => t.title)).toEqual(['b'])
  })
})

describe('useBagActions', () => {
  beforeEach(() => {
    window.localStorage.clear()
    setActivePinia(createPinia())
  })

  it('adicionar mostra um toast de sucesso com ação "Ver saco" que abre o saco', () => {
    const bag = useBagActions()
    const cart = useCartStore()
    const toasts = useToastStore()

    expect(bag.add(product(), 'L', 1)).toBe(true)
    const t = toasts.toasts[0]!
    expect(t.tone).toBe('success')
    expect(t.title).toBe('Adicionado ao saco')
    expect(t.message).toBe('Tee · Tamanho L')

    t.action!.run()
    expect(cart.isOpen).toBe(true)
  })

  it('produto esgotado mostra um toast de erro e não altera o saco', () => {
    const bag = useBagActions()
    expect(bag.add(product({ stock: 0 }), 'M')).toBe(false)
    expect(useToastStore().toasts[0]!.title).toBe('Artigo esgotado')
    expect(useCartStore().isEmpty).toBe(true)
  })

  it('quantidade máxima atingida mostra um toast de erro', () => {
    const bag = useBagActions()
    bag.add(product({ stock: 1 }), 'M')
    expect(bag.add(product({ stock: 1 }), 'M')).toBe(false)
    expect(useToastStore().toasts.at(-1)!.title).toBe('Quantidade máxima atingida')
  })

  it('remover oferece "Anular", que repõe a linha na mesma posição', () => {
    const bag = useBagActions()
    const cart = useCartStore()
    bag.add(product({ id: 1 }), 'M')
    bag.add(product({ id: 2, name: 'Hoodie' }), 'M')

    bag.remove(0)
    expect(cart.items.map((i) => i.product.id)).toEqual([2])

    useToastStore().toasts.at(-1)!.action!.run()
    expect(cart.items.map((i) => i.product.id)).toEqual([1, 2])
  })
})

describe('ToastHost', () => {
  beforeEach(() => setActivePinia(createPinia()))

  const mountHost = () =>
    mount(ToastHost, { global: { stubs: { Teleport: true } } })

  it('renderiza toasts e a ação fecha o toast depois de correr', async () => {
    const store = useToastStore()
    let ran = false
    store.show({
      title: 'Adicionado ao saco',
      message: 'Tee',
      action: {
        label: 'Ver saco',
        run: () => {
          ran = true
        },
      },
    })
    const wrapper = mountHost()
    await nextTick()

    expect(wrapper.text()).toContain('Adicionado ao saco')
    await wrapper.find('.toast__action').trigger('click')
    expect(ran).toBe(true)
    expect(store.toasts).toHaveLength(0)
  })

  it('o botão fechar e o fim da contagem dispensam o toast', async () => {
    const store = useToastStore()
    store.show({ title: 'um' })
    store.show({ title: 'dois' })
    const wrapper = mountHost()
    await nextTick()

    await wrapper.find('.toast__close').trigger('click')
    expect(store.toasts.map((t) => t.title)).toEqual(['dois'])

    await wrapper.find('.toast__timer').trigger('animationend')
    expect(store.toasts).toHaveLength(0)
  })

  it('erros usam role="alert"; sucesso usa role="status"', async () => {
    const store = useToastStore()
    store.show({ title: 'ok' })
    store.show({ title: 'falhou', tone: 'error' })
    const wrapper = mountHost()
    await nextTick()
    const roles = wrapper.findAll('.toast').map((t) => t.attributes('role'))
    expect(roles).toEqual(['status', 'alert'])
  })
})
