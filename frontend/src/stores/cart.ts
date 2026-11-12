import { computed, ref, watch } from 'vue'
import { acceptHMRUpdate, defineStore } from 'pinia'
import { get } from '@/api/client'
import type { Product } from '@/types'
import { fromCents, toCents } from '@/utils/format'
import { isSize, type Size } from '@/utils/product'

export const FREE_SHIPPING_THRESHOLD = 75
export const SHIPPING_FEE = 4.9
export const MAX_LINE_QTY = 10
export const CART_STORAGE_KEY = 'isla.cart.v1'

/** Only what the cart needs; persisted, so keep it small and stable. */
export interface CartProductSnapshot {
  id: number
  name: string
  sku: string
  price: string
  stock: number
  category_name: string
  /** Optional so carts saved before this field existed still load. */
  category?: number
}

export interface CartItem {
  product: CartProductSnapshot
  size: Size
  quantity: number
}

export interface CartState {
  items: CartItem[]
  isOpen: boolean
}

interface PersistedCart {
  v: 1
  items: CartItem[]
}

export interface StockAdjustment {
  name: string
  size: Size
  from: number
  to: number
}

function snapshot(p: Product): CartProductSnapshot {
  return {
    id: p.id,
    name: p.name,
    sku: p.sku ?? '',
    price: p.price,
    stock: p.stock ?? 0,
    category_name: p.category_name,
    category: p.category,
  }
}

function maxFor(stock: number): number {
  return Math.max(0, Math.min(stock, MAX_LINE_QTY))
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null
}

function isCartItem(value: unknown): value is CartItem {
  if (!isRecord(value) || !isRecord(value.product)) return false
  const p = value.product
  return (
    typeof p.id === 'number' &&
    typeof p.name === 'string' &&
    typeof p.sku === 'string' &&
    typeof p.price === 'string' &&
    typeof p.stock === 'number' &&
    typeof p.category_name === 'string' &&
    (p.category === undefined || typeof p.category === 'number') &&
    isSize(value.size) &&
    typeof value.quantity === 'number' &&
    Number.isInteger(value.quantity) &&
    value.quantity >= 1
  )
}

function storage(): Storage | null {
  try {
    return typeof window !== 'undefined' && window.localStorage ? window.localStorage : null
  } catch {
    return null
  }
}

export function loadCart(): CartItem[] {
  const raw = storage()?.getItem(CART_STORAGE_KEY)
  if (!raw) return []
  try {
    const parsed: unknown = JSON.parse(raw)
    if (!isRecord(parsed) || parsed.v !== 1 || !Array.isArray(parsed.items)) return []
    return parsed.items.filter(isCartItem).map((item) => ({
      ...item,
      quantity: Math.min(item.quantity, MAX_LINE_QTY),
    }))
  } catch {
    return []
  }
}

function saveCart(items: CartItem[]): void {
  const payload: PersistedCart = { v: 1, items }
  try {
    storage()?.setItem(CART_STORAGE_KEY, JSON.stringify(payload))
  } catch {
    // Quota or privacy mode: the cart still works for this session.
  }
}

export const useCartStore = defineStore('cart', () => {
  const items = ref<CartItem[]>(loadCart())
  const isOpen = ref(false)

  /* ---------- getters ---------- */
  const totalItemsCount = computed(() => items.value.reduce((n, item) => n + item.quantity, 0))

  const subtotalCents = computed(() =>
    items.value.reduce((sum, item) => sum + toCents(item.product.price) * item.quantity, 0),
  )
  const subtotalPrice = computed(() => fromCents(subtotalCents.value))

  const isEmpty = computed(() => items.value.length === 0)
  const hasFreeShipping = computed(
    () => subtotalCents.value >= toCents(FREE_SHIPPING_THRESHOLD),
  )
  const remainingForFreeShipping = computed(() =>
    fromCents(Math.max(0, toCents(FREE_SHIPPING_THRESHOLD) - subtotalCents.value)),
  )
  const freeShippingProgress = computed(() =>
    Math.min(1, subtotalCents.value / toCents(FREE_SHIPPING_THRESHOLD)),
  )
  const shippingCost = computed(() =>
    isEmpty.value || hasFreeShipping.value ? 0 : SHIPPING_FEE,
  )

  /* ---------- actions ---------- */
  function addItem(product: Product, size: Size, qty = 1): boolean {
    const stock = product.stock ?? 0
    const limit = maxFor(stock)
    if (limit <= 0 || qty <= 0) return false

    const existing = items.value.find((i) => i.product.id === product.id && i.size === size)
    if (existing) {
      existing.product = snapshot(product)
      const next = Math.min(existing.quantity + qty, limit)
      if (next === existing.quantity) return false
      existing.quantity = next
      return true
    }
    items.value.push({ product: snapshot(product), size, quantity: Math.min(qty, limit) })
    return true
  }

  function removeItem(index: number): void {
    if (index < 0 || index >= items.value.length) return
    items.value.splice(index, 1)
  }

  /** Puts a removed line back where it was (undo). Merges if the line was re-added meanwhile. */
  function restoreItem(index: number, item: CartItem): void {
    const existing = items.value.find((i) => i.product.id === item.product.id && i.size === item.size)
    if (existing) {
      existing.quantity = Math.min(existing.quantity + item.quantity, maxFor(item.product.stock) || 1)
      return
    }
    items.value.splice(Math.min(Math.max(index, 0), items.value.length), 0, item)
  }

  function updateQuantity(index: number, qty: number): void {
    const item = items.value[index]
    if (!item) return
    if (qty <= 0) {
      removeItem(index)
      return
    }
    item.quantity = Math.max(1, Math.min(Math.floor(qty), maxFor(item.product.stock) || 1))
  }

  function clearCart(): void {
    items.value = []
  }

  function open(): void {
    isOpen.value = true
  }

  function close(): void {
    isOpen.value = false
  }

  /**
   * Re-reads price and stock for every line. Lines that sold out are removed,
   * quantities above the new stock are clamped. Returns what changed.
   */
  async function refreshStock(): Promise<StockAdjustment[]> {
    const ids = [...new Set(items.value.map((i) => i.product.id))]
    const fresh = new Map<number, Product | null>()
    await Promise.all(
      ids.map(async (id) => {
        try {
          fresh.set(id, await get<Product>(`/api/v1/products/${id}/`))
        } catch {
          // Unknown errors keep the line as-is; only a confirmed product updates it.
          fresh.set(id, null)
        }
      }),
    )

    const adjustments: StockAdjustment[] = []
    const next: CartItem[] = []
    for (const item of items.value) {
      const p = fresh.get(item.product.id)
      if (!p) {
        next.push(item)
        continue
      }
      const limit = maxFor(p.stock ?? 0)
      const qty = Math.min(item.quantity, limit)
      if (qty !== item.quantity) {
        adjustments.push({ name: p.name, size: item.size, from: item.quantity, to: qty })
      }
      if (qty > 0) next.push({ product: snapshot(p), size: item.size, quantity: qty })
    }
    items.value = next
    return adjustments
  }

  /* ---------- persistence ---------- */
  watch(items, (value) => saveCart(value), { deep: true })

  if (typeof window !== 'undefined') {
    window.addEventListener('storage', (e: StorageEvent) => {
      if (e.key === CART_STORAGE_KEY) items.value = loadCart()
    })
  }

  return {
    items,
    isOpen,
    totalItemsCount,
    subtotalPrice,
    isEmpty,
    hasFreeShipping,
    remainingForFreeShipping,
    freeShippingProgress,
    shippingCost,
    addItem,
    removeItem,
    restoreItem,
    updateQuantity,
    clearCart,
    open,
    close,
    refreshStock,
  }
})

// Dev only: swap the store definition on hot reload instead of keeping a stale instance.
if (import.meta.hot) {
  import.meta.hot.accept(acceptHMRUpdate(useCartStore, import.meta.hot))
}
