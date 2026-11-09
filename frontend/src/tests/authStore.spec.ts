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
})
