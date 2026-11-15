<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { RouterView } from 'vue-router'
import { useAuth } from '@/stores/auth'
import { initSmoothScroll } from '@/utils/motion'
import { morphActive } from '@/utils/pageMorph'
import SiteHeader from '@/components/SiteHeader.vue'
import SiteFooter from '@/components/SiteFooter.vue'
import CartDrawer from '@/components/CartDrawer.vue'
import SizeGuideModal from '@/components/SizeGuideModal.vue'
import ToastHost from '@/components/ToastHost.vue'
import CursorFollower from '@/components/CursorFollower.vue'

const auth = useAuth()
const authReady = ref(false)
const sizeGuideOpen = ref(false)

/** O motor de motion só é pedido quando o browser está livre: nunca disputa o LCP. */
function whenIdle(task: () => void): void {
  if (typeof window.requestIdleCallback === 'function') {
    window.requestIdleCallback(task, { timeout: 1500 })
  } else {
    setTimeout(task, 200)
  }
}

onMounted(async () => {
  whenIdle(() => {
    // Sem efeito em touch, com prefers-reduced-motion e nos testes (devolve null).
    void initSmoothScroll().catch(() => undefined)
  })
  try {
    await auth.init()
  } finally {
    authReady.value = true
  }
})
</script>

<template>
  <div class="app">
    <a href="#main" class="skip-link">Saltar para o conteúdo</a>

    <div class="announcement micro" role="note">
      <span>Entrega gratuita em encomendas superiores a 75€</span>
      <span class="announcement__extra" aria-hidden="true">/</span>
      <span class="announcement__extra">Utiliza o cupão BEMVINDO10</span>
    </div>

    <SiteHeader :auth-ready="authReady" />

    <main id="main" class="main" tabindex="-1">
      <RouterView v-slot="{ Component, route }">
        <!-- Durante a transição partilhada card → detalhe, a View Transitions API trata do
             cruzamento; o out-in do Vue fica desligado para o detalhe montar de imediato. -->
        <Transition name="page" mode="out-in" :css="!morphActive">
          <component :is="Component" :key="route.path" />
        </Transition>
      </RouterView>
    </main>

    <SiteFooter @open-size-guide="sizeGuideOpen = true" />

    <CartDrawer />
    <SizeGuideModal :open="sizeGuideOpen" @close="sizeGuideOpen = false" />
    <ToastHost />
    <CursorFollower />
  </div>
</template>

<style scoped>
.app {
  display: flex;
  flex-direction: column;
  min-height: 100vh;
}
.skip-link {
  position: absolute;
  left: var(--s-4);
  top: -100px;
  z-index: 100;
  padding: var(--s-3) var(--s-4);
  background: var(--c-ink);
  color: var(--c-on-ink);
}
.skip-link:focus {
  top: var(--s-2);
  color: var(--c-on-ink);
}
.announcement {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: var(--s-3);
  min-height: 32px;
  padding: var(--s-2) var(--gutter);
  background: var(--c-night);
  color: var(--c-on-night);
  text-align: center;
}
.announcement__extra[aria-hidden] {
  color: var(--c-on-night-muted);
}
@media (max-width: 640px) {
  .announcement__extra {
    display: none;
  }
}
.main {
  flex: 1;
  /* O rodapé começa sempre abaixo da dobra: enquanto uma rota lazy ou os dados carregam,
     não aparece no ecrã para depois ser empurrado (isso era CLS 0,45 no detalhe). */
  min-height: 100vh;
  min-height: 100svh;
}
.main:focus {
  outline: none;
}

.page-enter-active,
.page-leave-active {
  transition:
    opacity var(--d-base) var(--ease-std),
    transform var(--d-slow) var(--ease-out);
}
.page-enter-from {
  opacity: 0;
  transform: translateY(12px);
}
.page-leave-to {
  opacity: 0;
}
</style>
