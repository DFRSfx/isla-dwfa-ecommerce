import { describe, it, expect } from 'vitest'
import { formatPrice, fromCents, toCents } from '@/utils/format'
import { badgeFor, fabricTone, isNew, isSize, stockState } from '@/utils/product'

/** Intl output uses a non-breaking space before €; normalise it for readable asserts. */
const plain = (s: string) => s.replace(/\s/g, ' ')

describe('utils/format', () => {
  it('formata preços em euros no formato pt-PT', () => {
    expect(plain(formatPrice('19.99'))).toBe('19,99 €')
    expect(plain(formatPrice(4.9))).toBe('4,90 €')
  })

  it('trata valores inválidos como 0', () => {
    expect(plain(formatPrice('abc'))).toBe('0,00 €')
  })

  it('converte para cêntimos sem erros de vírgula flutuante', () => {
    expect(toCents('0.1') + toCents('0.2')).toBe(30)
    expect(fromCents(toCents('19.99') * 3)).toBe(59.97)
  })
})

describe('utils/product', () => {
  const NOW = new Date('2026-11-11T12:00:00Z').getTime()
  const recent = '2026-11-01T12:00:00Z'
  const old = '2026-01-01T12:00:00Z'

  it('classifica o stock: esgotado, baixo (≤5) e normal', () => {
    expect(stockState({ stock: 0 })).toBe('out')
    expect(stockState({ stock: undefined })).toBe('out')
    expect(stockState({ stock: 5 })).toBe('low')
    expect(stockState({ stock: 6 })).toBe('ok')
  })

  it('considera novo um produto criado há 30 dias ou menos', () => {
    expect(isNew({ created_at: recent }, NOW)).toBe(true)
    expect(isNew({ created_at: old }, NOW)).toBe(false)
    expect(isNew({ created_at: 'not a date' }, NOW)).toBe(false)
  })

  it('escolhe um único badge por prioridade: esgotado > últimas unidades > novo', () => {
    expect(badgeFor({ stock: 0, created_at: recent }, NOW)?.tone).toBe('out')
    expect(badgeFor({ stock: 3, created_at: recent }, NOW)?.tone).toBe('low')
    expect(badgeFor({ stock: 20, created_at: recent }, NOW)?.tone).toBe('new')
    expect(badgeFor({ stock: 20, created_at: old }, NOW)).toBeNull()
  })

  it('valida tamanhos', () => {
    expect(isSize('M')).toBe(true)
    expect(isSize('XXL')).toBe(false)
    expect(isSize(3)).toBe(false)
  })

  it('distribui tons de tecido de 0 a 5, também para ids negativos', () => {
    expect(fabricTone(7)).toBe(1)
    expect(fabricTone(-1)).toBe(5)
  })
})
