<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { RouterView } from 'vue-router'
import { useAuth } from '@/stores/auth'
import { useFeaturedCoupon } from '@/stores/featuredCoupon'
import SiteHeader from '@/components/SiteHeader.vue'
import SiteFooter from '@/components/SiteFooter.vue'
import CartDrawer from '@/components/CartDrawer.vue'
import SizeGuideModal from '@/components/SizeGuideModal.vue'
import ToastHost from '@/components/ToastHost.vue'

const auth = useAuth()
const featuredCoupon = useFeaturedCoupon()
const authReady = ref(false)
const sizeGuideOpen = ref(false)

onMounted(async () => {
  void featuredCoupon.load()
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
      <template v-if="featuredCoupon.coupon">
        <span class="announcement__extra" aria-hidden="true">·</span>
        <span class="announcement__extra">
          Utiliza o cupão {{ featuredCoupon.coupon.code }} (−{{ featuredCoupon.coupon.discount_percent }}%)
        </span>
      </template>
    </div>

    <SiteHeader :auth-ready="authReady" />

    <main id="main" class="main" tabindex="-1">
      <RouterView v-slot="{ Component, route }">
        <Transition name="page" mode="out-in">
          <component :is="Component" :key="route.path" />
        </Transition>
      </RouterView>
    </main>

    <SiteFooter @open-size-guide="sizeGuideOpen = true" />

    <CartDrawer />
    <SizeGuideModal :open="sizeGuideOpen" @close="sizeGuideOpen = false" />
    <ToastHost />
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
  padding: var(--s-2) var(--s-4);
  background: var(--c-ink);
  color: var(--c-on-ink);
  border-radius: var(--r-md);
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
  background: var(--c-ink);
  color: var(--c-on-ink);
  text-align: center;
}
@media (max-width: 640px) {
  .announcement__extra {
    display: none;
  }
}
.main {
  flex: 1;
}
.main:focus {
  outline: none;
}

.page-enter-active,
.page-leave-active {
  transition:
    opacity var(--d-base) var(--ease-std),
    transform var(--d-base) var(--ease-std);
}
.page-enter-from {
  opacity: 0;
  transform: translateY(8px);
}
.page-leave-to {
  opacity: 0;
}
</style>
