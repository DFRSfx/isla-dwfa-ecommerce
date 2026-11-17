import { ref, computed } from 'vue'
import { acceptHMRUpdate, defineStore } from 'pinia'
import { ApiError, get, post, setTokenProvider } from '@/api/client'
import type { Me, TokenPair, TokenRefreshResponse } from '@/types'

function getSavedRefresh(): string | null {
  try {
    return typeof window !== 'undefined' && window.localStorage
      ? window.localStorage.getItem('refresh')
      : null
  } catch {
    return null
  }
}

function saveRefresh(token: string): void {
  try {
    if (typeof window !== 'undefined' && window.localStorage) {
      window.localStorage.setItem('refresh', token)
    }
  } catch {
    // ignore
  }
}

function clearSavedRefresh(): void {
  try {
    if (typeof window !== 'undefined' && window.localStorage) {
      window.localStorage.removeItem('refresh')
    }
  } catch {
    // ignore
  }
}

/**
 * Called when the API rejects the refresh token mid-session (revoked, expired, rotated
 * elsewhere). The router registers it to send the user to /login; keeping it a callback
 * avoids a store → router import cycle (the router already imports the store).
 */
let sessionExpiredHandler: (() => void) | null = null

export function onSessionExpired(handler: () => void): void {
  sessionExpiredHandler = handler
}

export const useAuth = defineStore('auth', () => {
  const access = ref<string | null>(null)
  const refresh = ref<string | null>(getSavedRefresh())
  const user = ref<Me | null>(null)

  const isLoggedIn = computed(() => user.value !== null)
  const isGestor = computed(() => user.value?.groups?.includes('gestores') ?? false)

  async function login(username: string, password: string): Promise<void> {
    const pair = await post<TokenPair>(
      '/api/v1/auth/token/',
      { username, password },
      { skipAuthRefresh: true },
    )
    access.value = pair.access
    refresh.value = pair.refresh
    saveRefresh(pair.refresh)
    user.value = await get<Me>('/api/v1/me/')
  }

  /** Clears the session locally; never waits on (or loops through) the network. */
  function clearSession(): void {
    access.value = null
    refresh.value = null
    user.value = null
    clearSavedRefresh()
  }

  async function logout(): Promise<void> {
    const currentRefresh = refresh.value
    // Clear first: the UI is logged out immediately, whatever the server says.
    clearSession()
    if (currentRefresh) {
      try {
        // Blacklisting the refresh token needs no access token; never retry through refresh.
        await post('/api/v1/auth/logout/', { refresh: currentRefresh }, { skipAuthRefresh: true })
      } catch {
        // Expired/unknown token or network error: the local session is already gone.
      }
    }
  }

  /** Several requests can 401 at once; they all share one refresh call. */
  let refreshing: Promise<string | null> | null = null

  function refreshAccess(): Promise<string | null> {
    if (!refresh.value) {
      clearSession()
      return Promise.resolve(null)
    }
    if (refreshing) return refreshing

    const token = refresh.value
    refreshing = (async () => {
      try {
        const pair = await post<TokenRefreshResponse>(
          '/api/v1/auth/token/refresh/',
          { refresh: token },
          { skipAuthRefresh: true },
        )
        access.value = pair.access
        if (pair.refresh) {
          refresh.value = pair.refresh
          saveRefresh(pair.refresh)
        }
        return pair.access
      } catch (e) {
        // Only a rejected token ends the session. A 429 (rate limit) or a network
        // error is temporary: keep the refresh token and try again later.
        if (e instanceof ApiError && (e.status === 400 || e.status === 401)) {
          clearSession()
          sessionExpiredHandler?.()
        }
        return null
      } finally {
        refreshing = null
      }
    })()
    return refreshing
  }

  async function restoreSession(): Promise<void> {
    if (!refresh.value) return
    const newAccess = await refreshAccess()
    if (!newAccess) return
    try {
      user.value = await get<Me>('/api/v1/me/')
    } catch (e) {
      if (e instanceof ApiError && e.status === 401) clearSession()
    }
  }

  /**
   * Restores the session from the saved refresh token, once per page load.
   * Every caller (App, router guard) awaits the same promise, so a protected page
   * opened by a reload waits for the session instead of bouncing to /login.
   */
  let initPromise: Promise<void> | null = null

  function init(): Promise<void> {
    initPromise ??= restoreSession()
    return initPromise
  }

  setTokenProvider(
    () => access.value,
    async () => await refreshAccess(),
  )

  return {
    access,
    refresh,
    user,
    isLoggedIn,
    isGestor,
    login,
    logout,
    refreshAccess,
    init,
    bootstrap: init,
  }
})

// Dev only: swap the store definition on hot reload instead of keeping a stale instance.
if (import.meta.hot) {
  import.meta.hot.accept(acceptHMRUpdate(useAuth, import.meta.hot))
}
