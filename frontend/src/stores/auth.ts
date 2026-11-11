import { ref, computed } from 'vue'
import { defineStore } from 'pinia'
import { get, post, setTokenProvider } from '@/api/client'
import type { Me, TokenPair } from '@/types'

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

export const useAuth = defineStore('auth', () => {
  const access = ref<string | null>(null)
  const refresh = ref<string | null>(getSavedRefresh())
  const user = ref<Me | null>(null)

  const isLoggedIn = computed(() => user.value !== null)
  const isGestor = computed(() => user.value?.groups?.includes('gestores') ?? false)

  async function login(username: string, password: string): Promise<void> {
    const pair = await post<TokenPair>('/api/v1/auth/token/', { username, password })
    access.value = pair.access
    refresh.value = pair.refresh
    saveRefresh(pair.refresh)
    user.value = await get<Me>('/api/v1/me/')
  }

  async function logout(): Promise<void> {
    const currentRefresh = refresh.value
    if (currentRefresh) {
      try {
        await post('/api/v1/auth/logout/', { refresh: currentRefresh })
      } catch {
        // ignore network/auth errors during logout so local session always clears
      }
    }
    access.value = null
    refresh.value = null
    user.value = null
    clearSavedRefresh()
  }

  async function refreshAccess(): Promise<string | null> {
    if (!refresh.value) {
      logout()
      return null
    }
    try {
      const pair = await post<TokenPair>('/api/v1/auth/token/refresh/', {
        refresh: refresh.value,
      })
      access.value = pair.access
      if (pair.refresh) {
        refresh.value = pair.refresh
        saveRefresh(pair.refresh)
      }
      return pair.access
    } catch {
      logout()
      return null
    }
  }

  async function init(): Promise<void> {
    if (refresh.value) {
      const newAccess = await refreshAccess()
      if (newAccess) {
        try {
          user.value = await get<Me>('/api/v1/me/')
        } catch {
          logout()
        }
      }
    }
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
  }
})
