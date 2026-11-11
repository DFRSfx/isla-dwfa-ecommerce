import gsap from 'gsap'
import { ScrollTrigger } from 'gsap/ScrollTrigger'
import Lenis from 'lenis'

gsap.registerPlugin(ScrollTrigger)

/**
 * Initializes Lenis smooth scrolling and binds it seamlessly with GSAP ScrollTrigger.
 */
export function initSmoothScroll(): Lenis {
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

  return lenis
}

export { gsap, ScrollTrigger, Lenis }
