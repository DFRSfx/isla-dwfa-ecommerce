import gsap from 'gsap'
import { ScrollTrigger } from 'gsap/ScrollTrigger'
import Lenis from 'lenis'

gsap.registerPlugin(ScrollTrigger)

let instance: Lenis | null = null

/**
 * Initializes Lenis smooth scrolling and binds it seamlessly with GSAP ScrollTrigger.
 * Idempotent: a second call returns the existing instance.
 */
export function initSmoothScroll(): Lenis {
  if (instance) return instance

  const lenis = new Lenis({
    duration: 1.2,
    easing: (t: number) => Math.min(1, 1.001 - Math.pow(2, -10 * t)),
    smoothWheel: true,
  })

  // Synchronize ScrollTrigger with Lenis scroll events
  lenis.on('scroll', ScrollTrigger.update)

  // Drive Lenis from GSAP's internal ticker
  gsap.ticker.add((time: number) => {
    lenis.raf(time * 1000)
  })

  gsap.ticker.lagSmoothing(0)

  instance = lenis
  return lenis
}

/** The running Lenis instance, or null before init / in tests. */
export function getLenis(): Lenis | null {
  return instance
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
  window.scrollTo({ top, behavior: 'smooth' })
}

export { gsap, ScrollTrigger, Lenis }
