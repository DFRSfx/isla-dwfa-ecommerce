import type { components, paths } from '@/api/schema'

export type ApiPaths = paths

export type Product = components['schemas']['Product'] & {
  attributes?: Record<string, unknown>
}
export type Category = components['schemas']['Category']
export type Order = components['schemas']['Order'] & {
  coupon_code?: string
  discount_percent?: number
}
export type OrderItem = components['schemas']['OrderItem']
export type OrderStatus = 'pending' | 'paid' | 'shipped' | 'cancelled'
export type Payment = components['schemas']['Payment']
export type Review = components['schemas']['Review']
export type Me = components['schemas']['Me']

export interface OrderTrackingStep {
  name: string
  timestamp: string
  isCompleted: boolean
}

export interface TokenPair {
  access: string
  refresh: string
}

export interface Paginated<T> {
  count: number
  next: string | null
  previous: string | null
  results: T[]
}

export interface Problem {
  type?: string
  title?: string
  status?: number
  detail?: string
  instance?: string
  [key: string]: unknown
}
