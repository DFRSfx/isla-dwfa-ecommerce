import gsap from 'gsap'
import { ScrollTrigger } from 'gsap/ScrollTrigger'
import { SplitText } from 'gsap/SplitText'
import Lenis from 'lenis'

/**
 * Motor de motion: GSAP + ScrollTrigger + SplitText + Lenis. Este módulo só é carregado
 * por `import()` dinâmico a partir de `utils/motion.ts` — nunca o importes estaticamente.
 * Motion engine, loaded only through the dynamic import in `utils/motion.ts`.
 */

gsap.registerPlugin(ScrollTrigger, SplitText)

export interface MotionEngine {
  gsap: typeof gsap
  ScrollTrigger: typeof ScrollTrigger
  SplitText: typeof SplitText
  createLenis: () => Lenis
}

export type MotionContext = ReturnType<typeof gsap.context>

function createLenis(): Lenis {
  const lenis = new Lenis({
    duration: 1.1,
    easing: (t: number) => Math.min(1, 1.001 - Math.pow(2, -10 * t)),
    smoothWheel: true,
    // Em touch o scroll é sempre o nativo (e em ecrãs só-touch o Lenis nem chega a ser criado).
    syncTouch: false,
  })

  lenis.on('scroll', ScrollTrigger.update)

  const tick = (time: number): void => {
    lenis.raf(time * 1000)
  }
  gsap.ticker.add(tick)
  gsap.ticker.lagSmoothing(0)

  const destroy = lenis.destroy.bind(lenis)
  lenis.destroy = () => {
    gsap.ticker.remove(tick)
    lenis.off('scroll', ScrollTrigger.update)
    destroy()
  }
  return lenis
}

let refreshTimer: ReturnType<typeof setTimeout> | undefined

/** O catálogo cresce quando os dados e as imagens chegam: os triggers recalculam posições. */
function watchLayout(): void {
  if (typeof ResizeObserver === 'undefined') return
  const observer = new ResizeObserver(() => {
    clearTimeout(refreshTimer)
    refreshTimer = setTimeout(() => ScrollTrigger.refresh(), 200)
  })
  observer.observe(document.body)
}

let created: MotionEngine | null = null

export function createEngine(): MotionEngine {
  if (created) return created
  watchLayout()
  created = { gsap, ScrollTrigger, SplitText, createLenis }
  return created
}
