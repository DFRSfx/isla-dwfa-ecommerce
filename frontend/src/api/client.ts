import createClient from 'openapi-fetch'
import type { paths } from '@/api/schema'
import type { Problem } from '@/types'

export const API_URL = import.meta.env.VITE_API_URL ?? 'http://localhost:8000'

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

export const api = createClient<paths>({ baseUrl: API_URL })

api.use({
  async onRequest({ request }) {
    const token = tokenGetter?.()
    if (token) {
      request.headers.set('Authorization', `Bearer ${token}`)
    }
    request.headers.set('Accept', 'application/json')
    return request
  },
  async onResponse({ request, response }) {
    if (response.status === 401 && tokenRefresher) {
      const newToken = await tokenRefresher()
      if (newToken) {
        request.headers.set('Authorization', `Bearer ${newToken}`)
        return fetch(request)
      }
    }
    return response
  },
})

export async function get<T>(
  path: string,
  query?: Record<string, string | number | undefined>,
): Promise<T> {
  const url = new URL(path, API_URL)
  if (query) {
    Object.entries(query).forEach(([k, v]) => {
      if (v !== undefined && v !== '') {
        url.searchParams.set(k, String(v))
      }
    })
  }

  const headers = new Headers({ Accept: 'application/json' })
  const token = tokenGetter?.()
  if (token) {
    headers.set('Authorization', `Bearer ${token}`)
  }

  let res = await fetch(url.toString(), { headers })
  if (res.status === 401 && tokenRefresher) {
    const newToken = await tokenRefresher()
    if (newToken) {
      headers.set('Authorization', `Bearer ${newToken}`)
      res = await fetch(url.toString(), { headers })
    }
  }

  if (!res.ok) {
    const body = (await res.json().catch(() => null)) as Problem | null
    throw new ApiError(res.status, body)
  }

  return (await res.json()) as T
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
  const headers = new Headers({
    'Content-Type': 'application/json',
    Accept: 'application/json',
  })
  const token = tokenGetter?.()
  if (token) {
    headers.set('Authorization', `Bearer ${token}`)
  }

  let res = await fetch(url.toString(), {
    method: 'POST',
    headers,
    body: data !== undefined ? JSON.stringify(data) : undefined,
  })

  if (res.status === 401 && tokenRefresher && !options.skipAuthRefresh) {
    const newToken = await tokenRefresher()
    if (newToken) {
      headers.set('Authorization', `Bearer ${newToken}`)
      res = await fetch(url.toString(), {
        method: 'POST',
        headers,
        body: data !== undefined ? JSON.stringify(data) : undefined,
      })
    }
  }

  if (!res.ok) {
    const body = (await res.json().catch(() => null)) as Problem | null
    throw new ApiError(res.status, body)
  }

  return (await res.json()) as T
}
