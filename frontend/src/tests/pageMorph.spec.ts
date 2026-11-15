import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest'
import { createMemoryHistory, createRouter } from 'vue-router'
import {
  canMorph,
  forgetProducts,
  installPageMorph,
  morphActive,
  morphProductId,
  recallProduct,
  rememberProduct,
  requestMorph,
} from '@/utils/pageMorph'
import type { Product } from '@/types'

function product(id: number): Product {
  return {
    id,
    name: `Tee ${id}`,
    sku: `ISL-${id}`,
    category: 1,
    category_name: 'T-Shirts',
    price: '30.00',
    stock: 20,
    is_active: true,
    created_at: '2026-11-01T10:00:00Z',
    updated_at: '2026-11-01T10:00:00Z',
    image_url: null,
    image_webp_url: null,
    image_thumb_url: null,
  }
}

type Update = () => Promise<void> | void

/** Simula a View Transitions API: corre o callback e resolve `finished` no fim. */
function stubViewTransitions() {
  const start = vi.fn<(update: Update) => { finished: Promise<void> }>((update) => ({
    finished: Promise.resolve().then(update),
  }))
  Object.defineProperty(document, 'startViewTransition', { value: start, configurable: true })
  return start
}

function makeRouter() {
  const Page = { template: '<div />' }
  return createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: '/products', name: 'products', component: Page },
      { path: '/products/:id(\\d+)', name: 'product', component: Page },
      { path: '/login', name: 'login', component: Page },
    ],
  })
}

describe('pageMorph (transição partilhada card → detalhe)', () => {
  beforeEach(() => {
    forgetProducts()
    morphProductId.value = null
    morphActive.value = false
  })

  afterEach(() => {
    Reflect.deleteProperty(document, 'startViewTransition')
    vi.unstubAllGlobals()
  })

  it('guarda o produto do card para o detalhe abrir sem skeleton', () => {
    rememberProduct(product(7))
    expect(recallProduct(7)?.name).toBe('Tee 7')
    expect(recallProduct(8)).toBeNull()
  })

  it('a pré-visualização tem limite: os produtos mais antigos saem', () => {
    for (let id = 1; id <= 45; id += 1) rememberProduct(product(id))
    expect(recallProduct(1)).toBeNull()
    expect(recallProduct(5)).toBeNull()
    expect(recallProduct(6)?.id).toBe(6)
    expect(recallProduct(45)?.id).toBe(45)
  })

  it('sem View Transitions API não há transição, mas o produto fica guardado', () => {
    expect(canMorph()).toBe(false)
    requestMorph(product(3))
    expect(morphProductId.value).toBeNull()
    expect(recallProduct(3)?.id).toBe(3)
  })

  it('com prefers-reduced-motion não há transição, mesmo com suporte do browser', () => {
    stubViewTransitions()
    vi.stubGlobal('matchMedia', (query: string) => ({
      matches: query === '(prefers-reduced-motion: reduce)',
      media: query,
      addEventListener: () => {},
      removeEventListener: () => {},
    }))
    expect(canMorph()).toBe(false)
    requestMorph(product(3))
    expect(morphProductId.value).toBeNull()
  })

  it('navegar do card para o detalhe corre a transição e limpa o estado no fim', async () => {
    const start = stubViewTransitions()
    const router = makeRouter()
    installPageMorph(router)
    await router.push('/products')

    requestMorph(product(4))
    expect(morphProductId.value).toBe(4)

    await router.push('/products/4')
    expect(start).toHaveBeenCalledTimes(1)
    expect(router.currentRoute.value.name).toBe('product')

    await vi.waitFor(() => expect(morphActive.value).toBe(false))
    expect(morphProductId.value).toBeNull()
  })

  it('o Voltar do browser e outras navegações não usam a transição', async () => {
    const start = stubViewTransitions()
    const router = makeRouter()
    installPageMorph(router)
    await router.push('/products')
    await router.push('/products/4')
    await router.push('/products')
    expect(start).not.toHaveBeenCalled()

    // Pedido que acaba noutro destino (ex.: guard redireciona): é descartado.
    requestMorph(product(9))
    await router.push('/login')
    expect(start).not.toHaveBeenCalled()
    expect(morphProductId.value).toBeNull()
    expect(morphActive.value).toBe(false)
  })
})
