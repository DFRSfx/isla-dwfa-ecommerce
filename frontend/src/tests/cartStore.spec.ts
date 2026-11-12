import { describe, it, expect, beforeEach } from 'vitest'
import { nextTick } from 'vue'
import { createPinia, setActivePinia } from 'pinia'
import { useCartStore, CART_STORAGE_KEY, loadCart } from '@/stores/cart'
import type { Product } from '@/types'

function product(overrides: Partial<Product> = {}): Product {
  return {
    id: 1,
    name: 'Tee Oversized',
    sku: 'ISL-001',
    category: 1,
    category_name: 'T-Shirts',
    price: '19.99',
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

describe('useCartStore', () => {
  beforeEach(() => {
    window.localStorage.clear()
    setActivePinia(createPinia())
  })

  it('merges lines by product id and size', () => {
    const cart = useCartStore()
    cart.addItem(product(), 'M', 1)
    cart.addItem(product(), 'M', 2)
    cart.addItem(product(), 'L', 1)
    expect(cart.items).toHaveLength(2)
    expect(cart.items[0]!.quantity).toBe(3)
    expect(cart.totalItemsCount).toBe(4)
  })

  it('clamps quantity to stock and rejects sold-out products', () => {
    const cart = useCartStore()
    expect(cart.addItem(product({ stock: 2 }), 'M', 5)).toBe(true)
    expect(cart.items[0]!.quantity).toBe(2)
    expect(cart.addItem(product({ id: 2, stock: 0 }), 'M', 1)).toBe(false)
    expect(cart.items).toHaveLength(1)
  })

  it('updateQuantity(…, 0) removes the line', () => {
    const cart = useCartStore()
    cart.addItem(product(), 'M', 2)
    cart.updateQuantity(0, 0)
    expect(cart.isEmpty).toBe(true)
  })

  it('sums the subtotal in cents', () => {
    const cart = useCartStore()
    cart.addItem(product(), 'M', 3)
    expect(cart.subtotalPrice).toBe(59.97)
    expect(cart.remainingForFreeShipping).toBe(15.03)
    expect(cart.shippingCost).toBe(4.9)
  })

  it('grants free shipping at exactly 75.00', () => {
    const cart = useCartStore()
    cart.addItem(product({ price: '25.00' }), 'M', 3)
    expect(cart.hasFreeShipping).toBe(true)
    expect(cart.remainingForFreeShipping).toBe(0)
    expect(cart.freeShippingProgress).toBe(1)
    expect(cart.shippingCost).toBe(0)
  })

  it('persists to localStorage and hydrates a new store', async () => {
    const cart = useCartStore()
    cart.addItem(product(), 'S', 2)
    await nextTick()
    expect(window.localStorage.getItem(CART_STORAGE_KEY)).toContain('"size":"S"')

    setActivePinia(createPinia())
    const again = useCartStore()
    expect(again.items).toHaveLength(1)
    expect(again.items[0]!.quantity).toBe(2)
  })

  it('treats corrupt storage as an empty cart', () => {
    window.localStorage.setItem(CART_STORAGE_KEY, '{not json')
    expect(loadCart()).toEqual([])
    window.localStorage.setItem(
      CART_STORAGE_KEY,
      JSON.stringify({ v: 1, items: [{ product: { id: 'x' }, size: 'M', quantity: 1 }] }),
    )
    expect(loadCart()).toEqual([])
  })
})
