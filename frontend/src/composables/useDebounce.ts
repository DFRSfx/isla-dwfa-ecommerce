import { ref, watch, type Ref } from 'vue'

export function useDebounce<T>(source: Ref<T>, delayMs: number = 300): Ref<T> {
  const debounced = ref(source.value) as Ref<T>
  let timeout: ReturnType<typeof setTimeout> | undefined

  watch(
    source,
    (newVal) => {
      if (timeout) {
        clearTimeout(timeout)
      }
      timeout = setTimeout(() => {
        debounced.value = newVal
      }, delayMs)
    },
    { flush: 'sync' },
  )

  return debounced
}
