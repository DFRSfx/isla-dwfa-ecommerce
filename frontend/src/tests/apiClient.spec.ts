import { describe, it, expect, vi, afterEach } from 'vitest'
import { api, setTokenProvider } from '@/api/client'

const json = (status: number, body: unknown) =>
  new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json' } })

describe('cliente openapi-fetch (middleware Bearer + renovação)', () => {
  afterEach(() => {
    vi.unstubAllGlobals()
  })

  it('os tipos vêm do schema: query conhecida compila, query desconhecida não (vue-tsc)', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn<(input: Request) => Promise<Response>>(async (input: Request) =>
        json(200, { url: input.url }),
      ),
    )
    const ok = await api.GET('/api/v1/products/', { params: { query: { search: 'lamp' } } })
    expect(String((ok.data as unknown as { url: string }).url)).toContain('search=lamp')

    // Compile-time contract (Ficha 04 · 2.1): `npm run type-check` fails if this line compiles.
    // @ts-expect-error `foo` is not a query parameter of /api/v1/products/ in schema.yaml
    await api.GET('/api/v1/products/', { params: { query: { foo: 1 } } })
  })

  it('a um 401 renova uma vez e repete o POST com o mesmo corpo e o novo token', async () => {
    let token = 'old'
    const refresher = vi.fn<() => Promise<string | null>>(async () => {
      token = 'new'
      return token
    })
    setTokenProvider(() => token, refresher)

    const seen: { auth: string | null; body: string }[] = []
    vi.stubGlobal(
      'fetch',
      vi.fn<(input: Request) => Promise<Response>>(async (input: Request) => {
        seen.push({ auth: input.headers.get('Authorization'), body: await input.text() })
        return seen.length === 1 ? json(401, { detail: 'expired' }) : json(200, { id: 7 })
      }),
    )

    const { data, response } = await api.POST('/api/v1/orders/{id}/pay/', {
      params: { path: { id: 7 } },
    })

    expect(response.status).toBe(200)
    expect(data).toEqual({ id: 7 })
    expect(refresher).toHaveBeenCalledTimes(1)
    expect(seen.map((s) => s.auth)).toEqual(['Bearer old', 'Bearer new'])
    expect(seen[1]!.body).toBe(seen[0]!.body)
  })
})
