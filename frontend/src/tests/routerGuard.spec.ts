import { describe, it, expect, vi, beforeEach } from 'vitest'
import { createPinia, setActivePinia } from 'pinia'
import router from '@/router'

/** Minimal fetch Response stand-in for the API client helpers. */
const reply = (status: number, body: unknown = {}) =>
  Promise.resolve({ ok: status < 400, status, json: () => Promise.resolve(body) })

/** Simulates the backend: refresh succeeds after `delayMs`, /me/ returns the user. */
function mockBackend(delayMs = 0) {
  return vi.fn<(...args: unknown[]) => Promise<unknown>>((url: unknown) => {
    const u = String(url)
    if (u.includes('/auth/token/refresh/')) {
      return new Promise((resolve) =>
        setTimeout(() => resolve(reply(200, { access: 'a1' })), delayMs),
      )
    }
    if (u.includes('/me/')) return reply(200, { id: 1, username: 'ana', groups: [] })
    return reply(404)
  })
}

describe('router guard (sessão ao recarregar a página)', () => {
  beforeEach(async () => {
    vi.restoreAllMocks()
    localStorage.clear()
    setActivePinia(createPinia())
    // Start each test from a public page.
    vi.stubGlobal('fetch', mockBackend())
    await router.push('/products')
  })

  it('com refresh token guardado, /orders/new espera a sessão e não redireciona para o login', async () => {
    localStorage.setItem('refresh', 'r1')
    setActivePinia(createPinia()) // store reads the saved token on creation, like a reload
    vi.stubGlobal('fetch', mockBackend(50)) // session restore is slower than navigation

    await router.push('/orders/new')
    expect(router.currentRoute.value.name).toBe('new-order')
  })

  it('se a renovação do token falhar num ecrã protegido, termina a sessão e vai para o login', async () => {
    localStorage.setItem('refresh', 'r1')
    setActivePinia(createPinia())
    await router.push('/orders')
    expect(router.currentRoute.value.name).toBe('orders')

    // The access token expired and the refresh token was revoked meanwhile.
    vi.stubGlobal(
      'fetch',
      vi.fn<(...args: unknown[]) => Promise<unknown>>((url: unknown) =>
        String(url).includes('/auth/token/refresh/')
          ? reply(401, { detail: 'Token is blacklisted' })
          : reply(401, { detail: 'Token expired' }),
      ),
    )
    const { get } = await import('@/api/client')
    await expect(get('/api/v1/orders/')).rejects.toThrow('Token expired')
    await vi.waitFor(() => expect(router.currentRoute.value.name).toBe('login'))

    expect(router.currentRoute.value.query.next).toBe('/orders')
    expect(localStorage.getItem('refresh')).toBeNull()
  })

  it('uma renovação falhada num ecrã público não muda de página', async () => {
    localStorage.setItem('refresh', 'r1')
    setActivePinia(createPinia())
    await router.push('/orders')
    await router.push('/products')

    vi.stubGlobal('fetch', vi.fn<(...args: unknown[]) => Promise<unknown>>(() => reply(401, { detail: 'Not authenticated' })))
    const { get } = await import('@/api/client')
    await expect(get('/api/v1/products/')).rejects.toThrow('Not authenticated')

    expect(router.currentRoute.value.name).toBe('products')
  })

  it('sem sessão, /orders/new redireciona para o login com ?next', async () => {
    await router.push('/orders/new')
    expect(router.currentRoute.value.name).toBe('login')
    expect(router.currentRoute.value.query.next).toBe('/orders/new')
  })

  it('com sessão, /login segue diretamente para o ?next', async () => {
    localStorage.setItem('refresh', 'r1')
    setActivePinia(createPinia())

    await router.push('/login?next=/orders')
    expect(router.currentRoute.value.name).toBe('orders')
  })

  it('ignora um ?next externo (open redirect) e vai para as encomendas', async () => {
    localStorage.setItem('refresh', 'r1')
    setActivePinia(createPinia())

    await router.push('/login?next=//evil.example')
    expect(router.currentRoute.value.name).toBe('orders')
  })
  it('/gestao/cupoes: um cliente com sessão não entra (volta ao catálogo)', async () => {
    localStorage.setItem('refresh', 'r1')
    setActivePinia(createPinia())

    await router.push('/gestao/cupoes')
    expect(router.currentRoute.value.name).toBe('products')
  })

  it('/gestao/cupoes: o gestor entra', async () => {
    localStorage.setItem('refresh', 'r1')
    setActivePinia(createPinia())
    vi.stubGlobal(
      'fetch',
      vi.fn<(...args: unknown[]) => Promise<unknown>>((url: unknown) => {
        const u = String(url)
        if (u.includes('/auth/token/refresh/')) return reply(200, { access: 'a1' })
        if (u.includes('/me/')) return reply(200, { id: 2, username: 'gestor', groups: ['gestores'] })
        return reply(404)
      }),
    )

    await router.push('/gestao/cupoes')
    expect(router.currentRoute.value.name).toBe('gestao-cupoes')
  })

  it('/gestao/cupoes sem sessão vai para o login com ?next', async () => {
    await router.push('/gestao/cupoes')
    expect(router.currentRoute.value.name).toBe('login')
    expect(router.currentRoute.value.query.next).toBe('/gestao/cupoes')
  })

  it('/conta/avaliacoes sem sessão redireciona para o login com ?next=/conta/avaliacoes', async () => {
    await router.push('/conta/avaliacoes')
    expect(router.currentRoute.value.name).toBe('login')
    expect(router.currentRoute.value.query.next).toBe('/conta/avaliacoes')
  })

  it('/conta/avaliacoes com sessão de cliente entra na rota', async () => {
    localStorage.setItem('refresh', 'r1')
    setActivePinia(createPinia())

    await router.push('/conta/avaliacoes')
    expect(router.currentRoute.value.name).toBe('minhas-avaliacoes')
  })
})
