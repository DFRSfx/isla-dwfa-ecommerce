import { createRouter, createWebHistory } from 'vue-router'
import 'vue-router'
import ProductsView from '@/views/ProductsView.vue'
import { onSessionExpired, useAuth } from '@/stores/auth'
import { getLenis } from '@/utils/motion'

declare module 'vue-router' {
  interface RouteMeta {
    requiresAuth?: boolean
    role?: 'gestores'
  }
}

const HEADER_OFFSET = -80
/** Matches the out-in page transition so the target exists before scrolling. */
const PAGE_TRANSITION_MS = 220

function wait(ms: number): Promise<void> {
  return new Promise((resolve) => setTimeout(resolve, ms))
}

const router = createRouter({
  history: createWebHistory(import.meta.env.BASE_URL),
  async scrollBehavior(to, from, savedPosition) {
    // Query-only changes (filters, pagination) keep the scroll position; views handle it.
    if (to.path === from.path && to.hash === from.hash) return false
    if (to.path !== from.path) await wait(PAGE_TRANSITION_MS)

    const lenis = getLenis()
    if (to.hash) {
      const el = document.querySelector<HTMLElement>(to.hash)
      if (!el) return { top: 0 }
      if (lenis) {
        lenis.scrollTo(el, { offset: HEADER_OFFSET })
        return false
      }
      return { el: to.hash, top: -HEADER_OFFSET, behavior: 'smooth' }
    }
    if (savedPosition) {
      if (lenis) {
        lenis.scrollTo(savedPosition.top, { immediate: true })
        return false
      }
      return savedPosition
    }
    if (lenis) {
      lenis.scrollTo(0, { immediate: true })
      return false
    }
    return { top: 0 }
  },
  routes: [
    {
      path: '/',
      redirect: { name: 'products' },
    },
    {
      path: '/products',
      name: 'products',
      component: ProductsView,
    },
    {
      path: '/products/:id(\\d+)',
      name: 'product',
      props: true,
      component: () => import('@/views/ProductView.vue'),
    },
    {
      path: '/login',
      name: 'login',
      component: () => import('@/views/LoginView.vue'),
    },
    {
      path: '/orders',
      name: 'orders',
      component: () => import('@/views/OrdersView.vue'),
      meta: { requiresAuth: true },
    },
    {
      path: '/orders/new',
      name: 'new-order',
      component: () => import('@/views/NewOrderView.vue'),
      meta: { requiresAuth: true },
    },
    {
      path: '/conta/avaliacoes',
      name: 'minhas-avaliacoes',
      component: () => import('@/views/MinhasAvaliacoesView.vue'),
      meta: { requiresAuth: true },
    },
    {
      // Só gestores: o guard esconde o ecrã, a API recusa na mesma (403) a quem não é.
      path: '/gestao/cupoes',
      name: 'gestao-cupoes',
      component: () => import('@/views/GestaoCuponsView.vue'),
      meta: { requiresAuth: true, role: 'gestores' },
    },
    {
      path: '/:pathMatch(.*)*',
      name: 'not-found',
      component: () => import('@/views/NotFoundView.vue'),
    },
  ],
})

router.beforeEach(async (to) => {
  const auth = useAuth()
  if (!to.meta.requiresAuth && to.name !== 'login') return

  // On a reload the session is still being restored; wait for it (shared promise).
  await auth.init()

  if (to.meta.requiresAuth && !auth.isLoggedIn) {
    return { name: 'login', query: { next: to.fullPath } }
  }

  // Escala M2: proteção baseada em papéis para backoffice/gestores
  if (to.meta.role === 'gestores' && !auth.isGestor) {
    return { name: 'products' }
  }
  // Already signed in: /login goes straight to where the user was heading.
  if (to.name === 'login' && auth.isLoggedIn) {
    const next = to.query.next
    return typeof next === 'string' && next.startsWith('/') && !next.startsWith('//')
      ? next
      : { name: 'orders' }
  }
})

// The refresh token was rejected mid-session: a protected screen goes to /login and comes
// back afterwards via ?next. Public screens (catalogue) stay where they are. On boot the
// current route is still START_LOCATION, so the guard above handles that case instead.
onSessionExpired(() => {
  const current = router.currentRoute.value
  if (current.meta.requiresAuth) {
    void router.push({ name: 'login', query: { next: current.fullPath } })
  }
})

export default router
