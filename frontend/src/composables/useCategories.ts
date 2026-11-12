import { ref, type Ref } from 'vue'
import { get } from '@/api/client'
import type { Category, Paginated } from '@/types'

/**
 * Categories rarely change, but several components need them (catalogue chips,
 * search panel). One request per page load, shared by everyone — the API is
 * rate-limited, so N components must not mean N requests.
 */
let pending: Promise<Category[]> | null = null

function load(): Promise<Category[]> {
  if (!pending) {
    pending = get<Paginated<Category>>('/api/v1/categories/')
      .then((page) => page.results)
      .catch((e: unknown) => {
        pending = null // allow a retry later
        throw e
      })
  }
  return pending
}

/** Test helper: forget the cached request. */
export function resetCategoriesCache(): void {
  pending = null
}

export function useCategories(): {
  categories: Ref<Category[]>
  status: Ref<'loading' | 'ok' | 'error'>
  ensure: () => Promise<void>
} {
  const categories = ref<Category[]>([])
  const status = ref<'loading' | 'ok' | 'error'>('loading')

  async function ensure(): Promise<void> {
    try {
      categories.value = await load()
      status.value = 'ok'
    } catch {
      status.value = 'error'
    }
  }

  return { categories, status, ensure }
}
