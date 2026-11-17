import { ref, watchEffect, type Ref } from 'vue'
import { ApiError } from '@/api/client'

export type FetchStatus = 'idle' | 'loading' | 'ok' | 'error'

export function useFetch<T>(load: () => Promise<T>) {
  const data = ref<T | null>(null) as Ref<T | null>
  const status = ref<FetchStatus>('idle')
  const error = ref<string | null>(null)
  /** HTTP status of the last failure (null for network errors). */
  const errorStatus = ref<number | null>(null)

  // Only the latest request may write state, so a slow earlier response never
  // overwrites a newer one when inputs change quickly (search, filters).
  let latest = 0

  async function run() {
    const id = ++latest
    status.value = 'loading'
    error.value = null
    errorStatus.value = null
    try {
      const result = await load()
      if (id !== latest) return
      data.value = result
      status.value = 'ok'
    } catch (e) {
      if (id !== latest) return
      status.value = 'error'
      error.value = e instanceof ApiError ? e.message : 'Sem ligação ao servidor.'
      errorStatus.value = e instanceof ApiError ? e.status : null
    }
  }

  watchEffect(() => {
    void run()
  })

  return { data, status, error, errorStatus, reload: run }
}
