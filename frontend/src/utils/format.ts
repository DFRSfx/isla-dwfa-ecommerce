const euro = new Intl.NumberFormat('pt-PT', {
  style: 'currency',
  currency: 'EUR',
  minimumFractionDigits: 2,
  maximumFractionDigits: 2,
})

/** Formats an API decimal string or a number as "19,99 €". Invalid input renders as 0. */
export function formatPrice(value: string | number): string {
  const n = typeof value === 'number' ? value : Number(value)
  return euro.format(Number.isFinite(n) ? n : 0)
}

/** Converts a price to integer cents so sums never accumulate float error. */
export function toCents(value: string | number): number {
  const n = typeof value === 'number' ? value : Number(value)
  return Number.isFinite(n) ? Math.round(n * 100) : 0
}

export function fromCents(cents: number): number {
  return Math.round(cents) / 100
}

export function formatDate(iso: string, withTime = false): string {
  const d = new Date(iso)
  if (Number.isNaN(d.getTime())) return ''
  return d.toLocaleString(
    'pt-PT',
    withTime ? { dateStyle: 'medium', timeStyle: 'short' } : { dateStyle: 'medium' },
  )
}
