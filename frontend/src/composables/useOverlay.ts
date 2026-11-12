import { nextTick, onBeforeUnmount, watch, type Ref } from 'vue'
import { setScrollLocked } from '@/utils/motion'

const FOCUSABLE =
  'a[href], button:not([disabled]), input:not([disabled]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"])'

let lockCount = 0
let savedPaddingRight = ''

function lockScroll(): void {
  lockCount += 1
  if (lockCount > 1 || typeof document === 'undefined') return
  const root = document.documentElement
  const scrollbar = window.innerWidth - root.clientWidth
  savedPaddingRight = root.style.paddingRight
  root.style.overflow = 'hidden'
  if (scrollbar > 0) root.style.paddingRight = `${scrollbar}px`
  setScrollLocked(true)
}

function unlockScroll(): void {
  if (lockCount === 0) return
  lockCount -= 1
  if (lockCount > 0 || typeof document === 'undefined') return
  const root = document.documentElement
  root.style.overflow = ''
  root.style.paddingRight = savedPaddingRight
  setScrollLocked(false)
}

/**
 * Open overlays, bottom to top. Only the top one reacts to Esc/Tab, so a confirm
 * dialog opened over the cart drawer closes itself without closing the drawer.
 */
const stack: { id: symbol; container: Ref<HTMLElement | null> }[] = []

export interface OverlayOptions {
  onClose: () => void
  container: Ref<HTMLElement | null>
  /** Element to focus on open; defaults to the first focusable inside the container. */
  initialFocus?: Ref<HTMLElement | null>
}

/**
 * Shared modal behaviour: Esc to close, Tab trapped inside the container,
 * focus restored to the opener on close, page scroll locked (Lenis aware, ref-counted).
 * Overlays stack: only the top-most one handles keys.
 */
export function useOverlay(isOpen: Ref<boolean>, options: OverlayOptions): void {
  const id = Symbol('overlay')
  let opener: HTMLElement | null = null
  let locked = false

  function focusables(): HTMLElement[] {
    const el = options.container.value
    if (!el) return []
    return Array.from(el.querySelectorAll<HTMLElement>(FOCUSABLE)).filter(
      (node) => node.offsetParent !== null || node === document.activeElement,
    )
  }

  function onKeydown(e: KeyboardEvent): void {
    if (stack[stack.length - 1]?.id !== id) return
    if (e.key === 'Escape') {
      e.stopPropagation()
      options.onClose()
      return
    }
    if (e.key !== 'Tab') return
    const items = focusables()
    const first = items[0]
    const last = items[items.length - 1]
    if (!first || !last) {
      e.preventDefault()
      return
    }
    const active = document.activeElement
    if (e.shiftKey && (active === first || !options.container.value?.contains(active))) {
      e.preventDefault()
      last.focus()
    } else if (!e.shiftKey && active === last) {
      e.preventDefault()
      first.focus()
    }
  }

  function activate(): void {
    opener = document.activeElement instanceof HTMLElement ? document.activeElement : null
    lockScroll()
    locked = true
    stack.push({ id, container: options.container })
    document.addEventListener('keydown', onKeydown, true)
    void nextTick(() => {
      const target = options.initialFocus?.value ?? focusables()[0] ?? options.container.value
      target?.focus({ preventScroll: true })
    })
  }

  function deactivate(restoreFocus: boolean): void {
    document.removeEventListener('keydown', onKeydown, true)
    const index = stack.findIndex((entry) => entry.id === id)
    if (index >= 0) stack.splice(index, 1)
    if (locked) {
      unlockScroll()
      locked = false
    }
    if (restoreFocus) {
      if (opener && document.contains(opener)) {
        opener.focus({ preventScroll: true })
      } else if (stack.length) {
        // The opener is gone (e.g. the removed cart line): keep focus inside the
        // overlay underneath instead of dropping it on <body>.
        stack[stack.length - 1]?.container.value?.focus({ preventScroll: true })
      }
    }
    opener = null
  }

  watch(
    isOpen,
    (open) => {
      if (typeof document === 'undefined') return
      if (open) activate()
      else deactivate(true)
    },
    { immediate: true },
  )

  onBeforeUnmount(() => {
    if (typeof document !== 'undefined') deactivate(false)
  })
}
