import type { Directive } from 'vue'
import { canAnimate, hasFinePointer, loadMotion } from '@/utils/motion'
import type { MotionContext } from '@/utils/motionEngine'

/**
 * Diretivas de motion da montra. Regras comuns:
 *  - o elemento nasce visível; só é escondido se, ao montar, estiver abaixo da dobra, e
 *    só depois de o motor carregar (nunca há conteúdo a piscar ou preso invisível);
 *  - `prefers-reduced-motion` desliga tudo;
 *  - cada elemento tem o seu `gsap.context`, revertido em `unmounted`.
 */

export type RevealKind = 'up' | 'lines' | 'wipe'
export interface RevealOptions {
  kind?: RevealKind
  /** Atraso em segundos (ex.: escalonar colunas da grelha). */
  delay?: number
}
type RevealBinding = RevealKind | RevealOptions | undefined

const contexts = new WeakMap<HTMLElement, MotionContext>()

/** Normaliza `v-reveal`, `v-reveal="'lines'"` e `v-reveal="{ kind, delay }"`. */
export function revealOptions(value: RevealBinding): Required<RevealOptions> {
  if (typeof value === 'string') return { kind: value, delay: 0 }
  const delay = typeof value?.delay === 'number' && value.delay > 0 ? value.delay : 0
  return { kind: value?.kind ?? 'up', delay }
}

/** Só anima o que ainda não está à vista: o que já se vê fica quieto. */
export function isBelowFold(top: number, viewportHeight: number): boolean {
  return top >= viewportHeight * 0.92
}

function release(el: HTMLElement): void {
  contexts.get(el)?.revert()
  contexts.delete(el)
  delete el.dataset.revealReady
}

/** Reveal ao entrar no viewport (ScrollTrigger, uma vez). */
export const vReveal: Directive<HTMLElement, RevealBinding> = {
  mounted(el, binding) {
    if (!canAnimate()) return
    if (!isBelowFold(el.getBoundingClientRect().top, window.innerHeight)) return
    const { kind, delay } = revealOptions(binding.value)

    void loadMotion().then(({ gsap, SplitText }) => {
      if (!el.isConnected) return

      const scrollTrigger = { trigger: el, start: 'top 90%', once: true }
      el.dataset.revealReady = ''

      const context = gsap.context(() => {
        if (kind === 'lines') {
          SplitText.create(el, {
            type: 'lines',
            mask: 'lines',
            autoSplit: true,
            onSplit: (self) =>
              gsap.from(self.lines, {
                yPercent: 108,
                duration: 1.1,
                ease: 'expo.out',
                stagger: 0.09,
                delay,
                scrollTrigger,
              }),
          })
        } else if (kind === 'wipe') {
          gsap.from(el, {
            clipPath: 'inset(0% 0% 100% 0%)',
            duration: 1.2,
            ease: 'expo.out',
            delay,
            scrollTrigger,
          })
        } else {
          gsap.from(el, {
            y: 36,
            autoAlpha: 0,
            duration: 0.9,
            ease: 'expo.out',
            delay,
            scrollTrigger,
            clearProps: 'transform,opacity,visibility',
          })
        }
      })
      contexts.set(el, context)
    })
  },
  unmounted: release,
}

const parallaxContexts = new WeakMap<HTMLElement, MotionContext>()

/**
 * Parallax subtil ligado ao scroll (scrub). O valor é o desvio em % da altura do elemento
 * (por omissão 5). Só com ponteiro fino: em touch o scroll nativo não é tocado.
 */
export const vParallax: Directive<HTMLElement, number | undefined> = {
  mounted(el, binding) {
    if (!canAnimate() || !hasFinePointer()) return
    const amount = typeof binding.value === 'number' ? binding.value : 5

    void loadMotion().then(({ gsap }) => {
      if (!el.isConnected) return
      const context = gsap.context(() => {
        gsap.fromTo(
          el,
          { yPercent: -amount },
          {
            yPercent: amount,
            ease: 'none',
            scrollTrigger: {
              trigger: el.parentElement ?? el,
              start: 'top bottom',
              end: 'bottom top',
              scrub: true,
            },
          },
        )
      })
      parallaxContexts.set(el, context)
    })
  },
  unmounted(el) {
    parallaxContexts.get(el)?.revert()
    parallaxContexts.delete(el)
  },
}
