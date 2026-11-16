import createClient from 'openapi-fetch'
import type { paths } from '@/api/schema'
import type { Problem } from '@/types'

/**
 * Where the API lives.
 * - Development: `VITE_API_URL` from `frontend/.env` (the Django runserver, via CORS).
 * - Production (compose.prod.yaml): built with `VITE_API_URL=""`, so the API is the same
 *   origin that served the SPA; Nginx forwards `/api/` to Gunicorn and there is no CORS.
 *   An empty base would make `new URL(path, '')` throw, hence the page origin.
 * - No `.env` at all: the dev API on port 8000.
 */
export function resolveApiUrl(configured: string | undefined, pageOrigin: string): string {
  if (configured === undefined) return 'http://localhost:8000'
  return configured === '' ? pageOrigin : configured
}

export const API_URL = resolveApiUrl(
  import.meta.env.VITE_API_URL,
  typeof window === 'undefined' ? 'http://localhost' : window.location.origin,
)

export class ApiError extends Error {
  status: number
  problem?: Problem

  constructor(status: number, problem?: Problem | string | null) {
    const message =
      typeof problem === 'object' && problem !== null
        ? problem.detail || problem.title || JSON.stringify(problem)
        : String(problem || `HTTP error ${status}`)
    super(message)
    this.name = 'ApiError'
    this.status = status
    if (typeof problem === 'object' && problem !== null) {
      this.problem = problem
    }
  }
}

type TokenGetter = () => string | null
type TokenRefresher = () => Promise<string | null>

let tokenGetter: TokenGetter | null = null
let tokenRefresher: TokenRefresher | null = null

export function setTokenProvider(getter: TokenGetter, refresher: TokenRefresher) {
  tokenGetter = getter
  tokenRefresher = refresher
}

/* ---------- The one place that knows about Bearer tokens and 401s ---------- */

/** Sends one attempt of a request with the given access token (or none). */
type Attempt = (accessToken: string | null) => Promise<Response>

/**
 * Bearer + the 401 → refresh → retry cycle, for every request the SPA makes.
 *
 * The request is sent with the current access token. On a 401 the token is refreshed
 * **once** (the store shares one refresh between concurrent callers) and the request is
 * sent again with the new token. If the refresh fails, or the retry is 401 again, that
 * response goes back to the caller: there is never a second refresh, so no loop.
 * `skipAuthRefresh` is for the auth endpoints themselves (refresh, logout).
 */
async function sendWithAuth(attempt: Attempt, skipAuthRefresh = false): Promise<Response> {
  const response = await attempt(tokenGetter?.() ?? null)
  if (response.status !== 401 || skipAuthRefresh || !tokenRefresher) return response

  const freshToken = await tokenRefresher()
  return freshToken ? attempt(freshToken) : response
}

function authHeaders(base: HeadersInit, accessToken: string | null): Headers {
  const headers = new Headers(base)
  headers.set('Accept', 'application/json')
  if (accessToken) headers.set('Authorization', `Bearer ${accessToken}`)
  return headers
}

/* ---------- Typed client (openapi-fetch), generated from schema.yaml ---------- */

/**
 * openapi-fetch builds a Request and hands it to this fetch. A Request body can be read
 * only once, so the retry uses a copy taken before the first attempt. `globalThis.fetch`
 * is resolved per call (not at import), which also lets tests stub it.
 */
function typedClientFetch(request: Request): Promise<Response> {
  const spare = request.clone()
  let first = true
  return sendWithAuth((accessToken) => {
    const source = first ? request : spare
    first = false
    return globalThis.fetch(new Request(source, { headers: authHeaders(source.headers, accessToken) }))
  })
}

export const api = createClient<paths>({ baseUrl: API_URL, fetch: typedClientFetch })

/* ---------- Small helpers used by the views ---------- */

async function parseOrThrow<T>(response: Response): Promise<T> {
  if (!response.ok) {
    const body = (await response.json().catch(() => null)) as Problem | null
    throw new ApiError(response.status, body)
  }
  return (await response.json()) as T
}

export async function get<T>(
  path: string,
  query?: Record<string, string | number | undefined>,
): Promise<T> {
  const url = new URL(path, API_URL)
  for (const [key, value] of Object.entries(query ?? {})) {
    if (value !== undefined && value !== '') url.searchParams.set(key, String(value))
  }

  const response = await sendWithAuth((accessToken) =>
    fetch(url.toString(), { headers: authHeaders({}, accessToken) }),
  )
  return parseOrThrow<T>(response)
}

export interface PostOptions {
  /**
   * Skip the 401 → refresh → retry cycle. Auth endpoints (refresh, logout) must set this:
   * otherwise a failing refresh triggers another refresh, and logout can loop forever.
   */
  skipAuthRefresh?: boolean
}

export async function post<T>(path: string, data?: unknown, options: PostOptions = {}): Promise<T> {
  const url = new URL(path, API_URL)
  const body = data !== undefined ? JSON.stringify(data) : undefined

  const response = await sendWithAuth(
    (accessToken) =>
      fetch(url.toString(), {
        method: 'POST',
        headers: authHeaders({ 'Content-Type': 'application/json' }, accessToken),
        body,
      }),
    options.skipAuthRefresh,
  )
  return parseOrThrow<T>(response)
}
