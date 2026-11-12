import { nextTick, ref } from 'vue'
import type { Router } from 'vue-router'
import { prefersReducedMotion } from '@/utils/motion'
import type { Product } from '@/types'

/**
 * Transição partilhada card → detalhe com a View Transitions API.
 *
 * Só para a frente e só quando o clique vem de um card: o Voltar do browser usa a
 * transição de página normal e a posição de scroll guardada pelo router, por isso o
 * histórico nunca fica preso a uma animação. Sem suporte do browser ou com
 * `prefers-reduced-motion`, a navegação é a de sempre.
 *
 * Shared-element transition, forward-only; Back keeps the regular page transition.
 */

export const MORPH_NAME = 'product-media'

/** Id do produto cujo card vai transformar-se na galeria (null = nenhum). */
export const morphProductId = ref<number | null>(null)
/** `true` enquanto a transição decorre: a transição de página do Vue fica desligada. */
export const morphActive = ref(false)

type ViewTransitionDocument = Document & {
  startViewTransition?: (update: () => Promise<void> | void) => { finished: Promise<void> }
}

export function canMorph(): boolean {
  return (
    typeof document !== 'undefined' &&
    typeof (document as ViewTransitionDocument).startViewTransition === 'function' &&
    !prefersReducedMotion()
  )
}

/* ---------- Pré-visualização: o detalhe abre já com os dados do card ---------- */

const previews = new Map<number, Product>()
const MAX_PREVIEWS = 40

/** Guarda o produto que o card já tem, para o detalhe não começar num skeleton. */
export function rememberProduct(product: Product): void {
  previews.delete(product.id)
  previews.set(product.id, product)
  if (previews.size > MAX_PREVIEWS) {
    const oldest = previews.keys().next().value
    if (oldest !== undefined) previews.delete(oldest)
  }
}

export function recallProduct(id: number): Product | null {
  return previews.get(id) ?? null
}

export function forgetProducts(): void {
  previews.clear()
}

/** Pedido pelo card: marca o produto e deixa o router decidir se há transição. */
export function requestMorph(product: Product): void {
  rememberProduct(product)
  morphProductId.value = canMorph() ? product.id : null
}

const SETTLE_TIMEOUT_MS = 900

function settle(ms: number): Promise<void> {
  return new Promise((resolve) => setTimeout(resolve, ms))
}

export function installPageMorph(router: Router): void {
  let navigated: (() => void) | null = null

  function reset(): void {
    morphActive.value = false
    morphProductId.value = null
  }

  // beforeResolve: o chunk da vista de detalhe já está carregado nesta altura.
  router.beforeResolve((to) => {
    const id = morphProductId.value
    if (id === null) return
    if (to.name !== 'product' || Number(to.params.id) !== id || !canMorph()) {
      reset()
      return
    }

    return new Promise<void>((resolve) => {
      const done = new Promise<void>((r) => {
        navigated = r
      })
      morphActive.value = true
      const transition = (document as ViewTransitionDocument).startViewTransition!(async () => {
        // O browser já fotografou o catálogo: a navegação pode avançar.
        resolve()
        await Promise.race([done, settle(SETTLE_TIMEOUT_MS)])
        // Deixa o Vue montar o detalhe e o router repor o scroll antes da segunda fotografia.
        await nextTick()
        await settle(0)
        await nextTick()
      })
      void transition.finished.catch(() => undefined).then(reset)
    })
  })

  router.afterEach(() => {
    navigated?.()
    navigated = null
    if (!morphActive.value) morphProductId.value = null
  })

  router.onError(() => {
    navigated?.()
    navigated = null
    reset()
  })
}
