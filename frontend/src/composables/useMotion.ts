import { onBeforeUnmount, onMounted, type Ref } from 'vue'
import { canAnimate, loadMotion } from '@/utils/motion'
import type { MotionContext, MotionEngine } from '@/utils/motionEngine'

/**
 * Corre `setup` dentro de um `gsap.context` limitado a `scope` e reverte tudo (tweens,
 * ScrollTriggers, SplitText) quando o componente desmonta — sem fugas entre rotas.
 * Com `prefers-reduced-motion` o setup nem chega a correr: o conteúdo fica como está.
 *
 * Runs `setup` in a `gsap.context` scoped to `scope` and reverts it on unmount.
 */
export function useMotion(
  scope: Ref<HTMLElement | null>,
  setup: (engine: MotionEngine, root: HTMLElement) => void,
): void {
  let context: MotionContext | null = null
  let alive = true

  onMounted(() => {
    if (!canAnimate()) return
    void loadMotion().then((engine) => {
      const root = scope.value
      if (!alive || !root) return
      context = engine.gsap.context(() => setup(engine, root), root)
    })
  })

  onBeforeUnmount(() => {
    alive = false
    context?.revert()
    context = null
  })
}
