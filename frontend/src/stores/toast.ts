import { ref } from 'vue'
import { acceptHMRUpdate, defineStore } from 'pinia'

export type ToastTone = 'success' | 'error' | 'info'

export interface ToastAction {
  label: string
  run: () => void
}

export interface Toast {
  id: number
  tone: ToastTone
  title: string
  message?: string
  action?: ToastAction
  /** Milliseconds before auto-dismiss; 0 keeps it until closed. */
  duration: number
}

export type ToastInput = Omit<Toast, 'id' | 'duration' | 'tone'> & {
  tone?: ToastTone
  duration?: number
}

export const DEFAULT_TOAST_MS = 4000
/** Older toasts are dropped beyond this so the stack never covers the page. */
export const MAX_TOASTS = 3

export const useToastStore = defineStore('toast', () => {
  const toasts = ref<Toast[]>([])
  let nextId = 1

  function show(input: ToastInput): number {
    const toast: Toast = {
      tone: 'success',
      duration: DEFAULT_TOAST_MS,
      ...input,
      id: nextId++,
    }
    toasts.value = [...toasts.value, toast].slice(-MAX_TOASTS)
    return toast.id
  }

  function dismiss(id: number): void {
    toasts.value = toasts.value.filter((t) => t.id !== id)
  }

  function clear(): void {
    toasts.value = []
  }

  return { toasts, show, dismiss, clear }
})

// Dev only: swap the store definition on hot reload instead of keeping a stale instance.
if (import.meta.hot) {
  import.meta.hot.accept(acceptHMRUpdate(useToastStore, import.meta.hot))
}
