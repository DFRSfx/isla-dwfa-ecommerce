import type Lenis from 'lenis'
import type { MotionEngine } from '@/utils/motionEngine'

/**
 * Fachada leve do sistema de motion. Este ficheiro fica no chunk crítico e por isso
 * NÃO importa GSAP nem Lenis: o motor (`motionEngine.ts`) só é pedido depois do
 * primeiro render, por `loadMotion()`.
 * Light facade: no static GSAP/Lenis import, so the motion engine stays out of the
 * critical chunk and never delays LCP or the catalogue.
 */

let instance: Lenis | null = null
let engine: Promise<MotionEngine> | null = null
let scrollLocked = false

function mediaMatches(query: string): boolean {
  return (
    typeof window !== 'undefined' &&
    typeof window.matchMedia === 'function' &&
    window.matchMedia(query).matches
  )
}

/** `prefers-reduced-motion: reduce` — parallax, reveals e transições longas ficam desligados. */
export function prefersReducedMotion(): boolean {
  return mediaMatches('(prefers-reduced-motion: reduce)')
}

/**
 * Há motion de montra? Não com `prefers-reduced-motion`, nem em ambientes sem
 * IntersectionObserver (browsers muito antigos, jsdom nos testes): aí o conteúdo
 * aparece logo e o motor nem é descarregado.
 */
export function canAnimate(): boolean {
  return (
    typeof window !== 'undefined' &&
    'IntersectionObserver' in window &&
    typeof window.requestAnimationFrame === 'function' &&
    !prefersReducedMotion()
  )
}

/** Rato ou trackpad: o único contexto com Lenis, parallax e cursor personalizado. */
export function hasFinePointer(): boolean {
  return mediaMatches('(hover: hover) and (pointer: fine)')
}

/** Lenis só com ponteiro fino e sem redução de movimento; em touch o scroll é o nativo. */
export function smoothScrollAllowed(): boolean {
  return hasFinePointer() && !prefersReducedMotion()
}

/** Carrega (uma vez) o chunk com GSAP + ScrollTrigger + SplitText + Lenis. */
export function loadMotion(): Promise<MotionEngine> {
  engine ??= import('@/utils/motionEngine').then((m) => m.createEngine())
  return engine
}

/**
 * Liga o Lenis ao ScrollTrigger. Idempotente; devolve `null` quando o scroll suave não
 * se aplica (touch, reduced motion, testes).
 */
export async function initSmoothScroll(): Promise<Lenis | null> {
  if (instance) return instance
  if (!smoothScrollAllowed()) return null

  const { createLenis } = await loadMotion()
  if (instance) return instance
  if (!smoothScrollAllowed()) return null

  instance = createLenis()
  // Um drawer ou modal pode ter aberto enquanto o motor carregava.
  if (scrollLocked) instance.stop()

  // O utilizador pode ligar "reduzir movimento" a meio da sessão.
  const query = window.matchMedia('(prefers-reduced-motion: reduce)')
  const onChange = (event: MediaQueryListEvent): void => {
    if (!event.matches) return
    query.removeEventListener('change', onChange)
    destroySmoothScroll()
  }
  query.addEventListener('change', onChange)

  return instance
}

export function destroySmoothScroll(): void {
  instance?.destroy()
  instance = null
}

/** The running Lenis instance, or null before init / on touch / in tests. */
export function getLenis(): Lenis | null {
  return instance
}

/** Chamado pelo `useOverlay`: o Lenis pára enquanto houver um modal ou drawer aberto. */
export function setScrollLocked(locked: boolean): void {
  scrollLocked = locked
  if (!instance) return
  if (locked) instance.stop()
  else instance.start()
}

/** Scrolls to an element or y offset, through Lenis when it is running. */
export function scrollToTarget(target: HTMLElement | number, offset = 0): void {
  if (instance) {
    instance.scrollTo(target, { offset })
    return
  }
  const top =
    typeof target === 'number'
      ? target
      : target.getBoundingClientRect().top + window.scrollY + offset
  window.scrollTo({ top, behavior: prefersReducedMotion() ? 'auto' : 'smooth' })
}
