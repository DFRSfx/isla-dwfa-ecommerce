import { describe, it, expect } from 'vitest'
import { resolveApiUrl } from '@/api/client'

describe('resolveApiUrl (onde está a API)', () => {
  it('desenvolvimento: usa o VITE_API_URL do .env', () => {
    expect(resolveApiUrl('http://localhost:8000', 'http://localhost:5173')).toBe(
      'http://localhost:8000',
    )
  })

  it('produção (compose.prod.yaml): VITE_API_URL vazio = a mesma origem que serviu a SPA', () => {
    expect(resolveApiUrl('', 'http://localhost')).toBe('http://localhost')
    // e um caminho relativo resolve-se contra essa origem sem rebentar
    expect(new URL('/api/v1/products/', resolveApiUrl('', 'http://localhost')).href).toBe(
      'http://localhost/api/v1/products/',
    )
  })

  it('sem .env nenhum: cai para a API de desenvolvimento na porta 8000', () => {
    expect(resolveApiUrl(undefined, 'http://localhost:5173')).toBe('http://localhost:8000')
  })
})
