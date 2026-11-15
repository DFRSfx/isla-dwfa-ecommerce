import type { InjectionKey } from 'vue'
import type { Product } from '@/types'

export const SIZES = ['XS', 'S', 'M', 'L', 'XL'] as const
export type Size = (typeof SIZES)[number]

export function isSize(value: unknown): value is Size {
  return typeof value === 'string' && (SIZES as readonly string[]).includes(value)
}

export const LOW_STOCK_THRESHOLD = 5
export const NEW_PRODUCT_DAYS = 30

export type StockState = 'out' | 'low' | 'ok'

export function stockState(p: Pick<Product, 'stock'>): StockState {
  const stock = p.stock ?? 0
  if (stock <= 0) return 'out'
  if (stock <= LOW_STOCK_THRESHOLD) return 'low'
  return 'ok'
}

export function isNew(p: Pick<Product, 'created_at'>, now: number = Date.now()): boolean {
  const created = new Date(p.created_at).getTime()
  if (Number.isNaN(created)) return false
  return now - created <= NEW_PRODUCT_DAYS * 24 * 60 * 60 * 1000
}

export type ProductBadge = { label: string; tone: 'new' | 'low' | 'out' }

/** One badge per card, by priority: sold out > low stock > new. */
export function badgeFor(
  p: Pick<Product, 'stock' | 'created_at'>,
  now: number = Date.now(),
): ProductBadge | null {
  const state = stockState(p)
  if (state === 'out') return { label: 'Esgotado', tone: 'out' }
  if (state === 'low') return { label: 'Últimas unidades', tone: 'low' }
  if (isNew(p, now)) return { label: 'Novo', tone: 'new' }
  return null
}

/** Six fixed fabric tones; the product id picks one so the grid isn't uniformly black. */
export const FABRIC_TONES = 6

export function fabricTone(seed: number): number {
  return ((seed % FABRIC_TONES) + FABRIC_TONES) % FABRIC_TONES
}

/** Resolução da fotografia nos cards: a grelha fornece-a por `provide` (ver CatalogTile). */
export type CardImageVariant = 'thumb' | 'detail'
export const CARD_IMAGE_VARIANT: InjectionKey<CardImageVariant> = Symbol('card-image-variant')
