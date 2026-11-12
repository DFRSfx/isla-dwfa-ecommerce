import { describe, it, expect, beforeEach, vi } from 'vitest'
import { setActivePinia, createPinia } from 'pinia'
import { useAuth } from '@/stores/auth'

describe('Auth Store', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    localStorage.clear()
    vi.restoreAllMocks()
  })

  it('login guarda o refresh no localStorage e carrega o user', async () => {
    const fetchMock = vi
      .fn<(...args: unknown[]) => Promise<unknown>>()
      .mockImplementation((url: unknown) => {
        const urlStr = String(url)
        if (urlStr.includes('/auth/token/')) {
          return Promise.resolve({
            ok: true,
            status: 200,
            json: () =>
              Promise.resolve({
                access: 'access-jwt-token',
                refresh: 'refresh-jwt-token',
              }),
          })
        }
        if (urlStr.includes('/me/')) {
          return Promise.resolve({
            ok: true,
            status: 200,
            json: () => Promise.resolve({ id: 1, username: 'cliente1', groups: [] }),
          })
        }
        return Promise.reject(new Error(`Unexpected url ${urlStr}`))
      })

    vi.stubGlobal('fetch', fetchMock)

    const auth = useAuth()
    await auth.login('cliente1', 'pass1234')

    expect(auth.access).toBe('access-jwt-token')
    expect(auth.refresh).toBe('refresh-jwt-token')
    expect(localStorage.getItem('refresh')).toBe('refresh-jwt-token')
    expect(auth.user).toEqual({ id: 1, username: 'cliente1', groups: [] })
    expect(auth.isLoggedIn).toBe(true)
  })

  /** Minimal fetch Response stand-in for the client helpers. */
  const reply = (status: number, body: unknown = {}) =>
    Promise.resolve({ ok: status < 400, status, json: () => Promise.resolve(body) })

  it('um 429 no refresh mantém o refresh token (não termina a sessão)', async () => {
    localStorage.setItem('refresh', 'r1')
    vi.stubGlobal('fetch', vi.fn<(...args: unknown[]) => Promise<unknown>>(() => reply(429, { detail: 'Throttled' })))

    const auth = useAuth()
    expect(await auth.refreshAccess()).toBeNull()
    expect(auth.refresh).toBe('r1')
    expect(localStorage.getItem('refresh')).toBe('r1')
  })

  it('um 401 no refresh termina a sessão sem entrar em ciclo', async () => {
    localStorage.setItem('refresh', 'r1')
    const fetchMock = vi.fn<(...args: unknown[]) => Promise<unknown>>(() => reply(401))
    vi.stubGlobal('fetch', fetchMock)

    const auth = useAuth()
    expect(await auth.refreshAccess()).toBeNull()
    expect(auth.refresh).toBeNull()
    expect(localStorage.getItem('refresh')).toBeNull()
    expect(fetchMock).toHaveBeenCalledTimes(1)
  })

  it('pedidos de refresh simultâneos partilham um único pedido', async () => {
    localStorage.setItem('refresh', 'r1')
    const fetchMock = vi.fn<(...args: unknown[]) => Promise<unknown>>(() => reply(200, { access: 'a2' }))
    vi.stubGlobal('fetch', fetchMock)

    const auth = useAuth()
    const [a, b, c] = await Promise.all([auth.refreshAccess(), auth.refreshAccess(), auth.refreshAccess()])
    expect([a, b, c]).toEqual(['a2', 'a2', 'a2'])
    expect(fetchMock).toHaveBeenCalledTimes(1)
  })

  it('logout limpa a sessão local mesmo que o servidor responda 401, com um só pedido', async () => {
    localStorage.setItem('refresh', 'r1')
    const fetchMock = vi.fn<(...args: unknown[]) => Promise<unknown>>(() => reply(401))
    vi.stubGlobal('fetch', fetchMock)

    const auth = useAuth()
    await auth.logout()
    expect(auth.refresh).toBeNull()
    expect(auth.isLoggedIn).toBe(false)
    expect(fetchMock).toHaveBeenCalledTimes(1)
  })
})
