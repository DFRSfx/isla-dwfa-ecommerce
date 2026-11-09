import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest'
import { ref } from 'vue'
import { useDebounce } from '@/composables/useDebounce'

describe('useDebounce', () => {
  beforeEach(() => {
    vi.useFakeTimers()
  })

  afterEach(() => {
    vi.useRealTimers()
  })

  it('debounces updates to the source ref after specified delay', () => {
    const text = ref('initial')
    const debounced = useDebounce(text, 300)

    expect(debounced.value).toBe('initial')

    text.value = 'updated'
    expect(debounced.value).toBe('initial')

    vi.advanceTimersByTime(200)
    expect(debounced.value).toBe('initial')

    vi.advanceTimersByTime(100)
    expect(debounced.value).toBe('updated')
  })
})
