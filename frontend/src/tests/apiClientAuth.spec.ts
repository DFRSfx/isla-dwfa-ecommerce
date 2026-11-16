import { describe, it, expect, vi, afterEach } from 'vitest'
import { ApiError, api, get, post, setTokenProvider } from '@/api/client'

/**
 * The 401 → refresh → retry cycle, checked once per way the SPA talks to the API:
 * `get`, `post` and the typed `openapi-fetch` client. All three must behave alike.
 */

const json = (status: number, body: unknown) =>
  new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json' } })

interface Seen {
  auth: string | null
  body: string
}

/** Records what reached the network, whether fetch got (url, init) or a Request. */
function stubFetch(statuses: number[]): Seen[] {
  const seen: Seen[] = []
  vi.stubGlobal(
    'fetch',
    vi.fn<(input: RequestInfo | URL, init?: RequestInit) => Promise<Response>>(async (input, init) => {
      const req = input instanceof Request ? input : new Request(String(input), init)
      seen.push({ auth: req.headers.get('Authorization'), body: await req.text() })
      const status = statuses[seen.length - 1] ?? 200
      return json(status, status === 200 ? { ok: true } : { detail: `HTTP ${status}` })
    }),
  )
  return seen
}

/** Each way of calling the API, reduced to "the final HTTP status it reports". */
const callers: [string, () => Promise<number>][] = [
  [
    'get()',
    () =>
      get('/api/v1/orders/').then(
        () => 200,
        (e: unknown) => (e instanceof ApiError ? e.status : -1),
      ),
  ],
  [
    'post()',
    () =>
      post('/api/v1/orders/', { items: [] }).then(
        () => 200,
        (e: unknown) => (e instanceof ApiError ? e.status : -1),
      ),
  ],
  [
    'api.POST (openapi-fetch)',
    async () => (await api.POST('/api/v1/orders/{id}/pay/', { params: { path: { id: 1 } } })).response.status,
  ],
]

describe.each(callers)('ciclo 401 → renovar → repetir: %s', (_name, call) => {
  afterEach(() => {
    vi.unstubAllGlobals()
  })

  it('envia Bearer, a um 401 renova uma vez e repete com o novo token e o mesmo corpo', async () => {
    let token = 'old'
    const refresher = vi.fn<() => Promise<string | null>>(async () => (token = 'new'))
    setTokenProvider(() => token, refresher)
    const seen = stubFetch([401, 200])

    expect(await call()).toBe(200)
    expect(refresher).toHaveBeenCalledTimes(1)
    expect(seen.map((s) => s.auth)).toEqual(['Bearer old', 'Bearer new'])
    expect(seen[1]!.body).toBe(seen[0]!.body)
  })

  it('se a renovação falhar não repete e o 401 original chega ao chamador', async () => {
    const refresher = vi.fn<() => Promise<string | null>>(async () => null)
    setTokenProvider(() => 'old', refresher)
    const seen = stubFetch([401])

    expect(await call()).toBe(401)
    expect(refresher).toHaveBeenCalledTimes(1)
    expect(seen).toHaveLength(1)
  })

  it('renova só uma vez: um segundo 401 depois da renovação não entra em ciclo', async () => {
    const refresher = vi.fn<() => Promise<string | null>>(async () => 'new')
    setTokenProvider(() => 'old', refresher)
    const seen = stubFetch([401, 401])

    expect(await call()).toBe(401)
    expect(refresher).toHaveBeenCalledTimes(1)
    expect(seen).toHaveLength(2)
  })

  it('sem sessão não envia Authorization', async () => {
    setTokenProvider(() => null, async () => null)
    const seen = stubFetch([200])

    expect(await call()).toBe(200)
    expect(seen[0]!.auth).toBeNull()
  })
})

describe('post() com skipAuthRefresh (endpoints de autenticação)', () => {
  afterEach(() => {
    vi.unstubAllGlobals()
  })

  it('um 401 não tenta renovar: evita que o próprio refresh/logout entre em ciclo', async () => {
    const refresher = vi.fn<() => Promise<string | null>>(async () => 'new')
    setTokenProvider(() => 'old', refresher)
    const seen = stubFetch([401])

    await expect(
      post('/api/v1/auth/token/refresh/', { refresh: 'r' }, { skipAuthRefresh: true }),
    ).rejects.toThrow('HTTP 401')
    expect(refresher).not.toHaveBeenCalled()
    expect(seen).toHaveLength(1)
  })
})
