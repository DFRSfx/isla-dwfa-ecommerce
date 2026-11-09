import { ref, watchEffect, type Ref } from 'vue'
import { ApiError } from '@/api/client'

export type FetchStatus = 'idle' | 'loading' | 'ok' | 'error'

export function useFetch<T>(load: () => Promise<T>) {
  const data = ref<T | null>(null) as Ref<T | null>
  const status = ref<FetchStatus>('idle')
  const error = ref<string | null>(null)

  async function run() {
    status.value = 'loading'
    error.value = null
    try {
      data.value = await load()
      status.value = 'ok'
    } catch (e) {
      status.value = 'error'
      error.value = e instanceof ApiError ? e.message : 'Network error'
    }
  }

  watchEffect(() => {
    void run()
  })

  return { data, status, error, reload: run }
}
