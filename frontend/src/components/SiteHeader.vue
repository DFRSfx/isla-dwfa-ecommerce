<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { RouterLink, useRoute } from 'vue-router'
import { useAuth } from '@/stores/auth'
import { useCartStore } from '@/stores/cart'
import SearchPanel from '@/components/SearchPanel.vue'
import AccountMenu from '@/components/AccountMenu.vue'

defineProps<{ authReady: boolean }>()

const auth = useAuth()
const cart = useCartStore()
const route = useRoute()

const searchOpen = ref(false)
const menuOpen = ref(false)

watch(
  () => route.fullPath,
  () => {
    menuOpen.value = false
    searchOpen.value = false
  },
)

function openSearch(): void {
  menuOpen.value = false
  searchOpen.value = true
}

/** "/" opens search from anywhere, unless the user is typing in a field. */
function onGlobalKey(e: KeyboardEvent): void {
  if (e.key !== '/' || e.metaKey || e.ctrlKey || e.altKey || searchOpen.value) return
  const t = e.target as HTMLElement | null
  if (t && (t.isContentEditable || ['INPUT', 'TEXTAREA', 'SELECT'].includes(t.tagName))) return
  e.preventDefault()
  openSearch()
}

onMounted(() => document.addEventListener('keydown', onGlobalKey))
onBeforeUnmount(() => document.removeEventListener('keydown', onGlobalKey))
</script>

<template>
  <header class="header">
    <div class="container header__bar">
      <div class="header__left">
        <button
          type="button"
          class="icon-btn header__menu"
          :aria-expanded="menuOpen"
          aria-controls="mobile-nav"
          :aria-label="menuOpen ? 'Fechar menu' : 'Abrir menu'"
          @click="menuOpen = !menuOpen"
        >
          <svg width="18" height="18" viewBox="0 0 18 18" aria-hidden="true">
            <path v-if="!menuOpen" d="M2 6h14M2 12h14" stroke="currentColor" stroke-width="1.5" />
            <path v-else d="M4 4l10 10M14 4L4 14" stroke="currentColor" stroke-width="1.5" />
          </svg>
        </button>
        <nav class="header__nav" aria-label="Principal">
          <RouterLink :to="{ name: 'products' }" class="nav-link kicker" exact-active-class="is-active">
            Loja
          </RouterLink>
          <RouterLink
            v-if="auth.isLoggedIn"
            :to="{ name: 'orders' }"
            class="nav-link kicker"
            active-class="is-active"
          >
            Encomendas
          </RouterLink>
        </nav>
      </div>

      <RouterLink :to="{ name: 'products' }" class="logo" aria-label="ISLA Studio, página inicial">
        <span class="logo__isla">ISLA</span> <span class="logo__studio">Studio</span>
      </RouterLink>

      <div class="header__right">
        <button
          type="button"
          class="search-trigger"
          aria-label="Pesquisar (atalho: /)"
          aria-haspopup="dialog"
          :aria-expanded="searchOpen"
          @click="openSearch"
        >
          <svg width="18" height="18" viewBox="0 0 18 18" aria-hidden="true">
            <circle cx="8" cy="8" r="5.5" fill="none" stroke="currentColor" stroke-width="1.5" />
            <path d="M12 12l4 4" stroke="currentColor" stroke-width="1.5" />
          </svg>
          <span class="search-trigger__label">Pesquisar</span>
          <kbd class="search-trigger__kbd" aria-hidden="true">/</kbd>
        </button>

        <span v-if="!authReady" class="skeleton account-skeleton" aria-hidden="true" />
        <AccountMenu v-else />

        <button
          type="button"
          class="cart-btn"
          :aria-label="`Abrir saco, ${cart.totalItemsCount} ${cart.totalItemsCount === 1 ? 'artigo' : 'artigos'}`"
          aria-haspopup="dialog"
          @click="cart.open()"
        >
          <span class="cart-btn__label kicker" aria-hidden="true">Saco</span>
          <svg class="cart-btn__icon" width="20" height="20" viewBox="0 0 20 20" aria-hidden="true">
            <path
              d="M4 7h12l-1 11H5L4 7zM7 7V5.5a3 3 0 0 1 6 0V7"
              fill="none"
              stroke="currentColor"
              stroke-width="1.5"
            />
          </svg>
          <span
            v-if="cart.totalItemsCount > 0"
            :key="cart.totalItemsCount"
            class="cart-btn__badge num"
            aria-hidden="true"
          >
            {{ cart.totalItemsCount > 99 ? '99+' : cart.totalItemsCount }}
          </span>
        </button>
      </div>
    </div>

    <Transition name="mnav">
      <nav v-if="menuOpen" id="mobile-nav" class="mnav" aria-label="Menu">
        <button type="button" class="mnav__search" @click="openSearch">
          <svg width="16" height="16" viewBox="0 0 18 18" aria-hidden="true">
            <circle cx="8" cy="8" r="5.5" fill="none" stroke="currentColor" stroke-width="1.5" />
            <path d="M12 12l4 4" stroke="currentColor" stroke-width="1.5" />
          </svg>
          Pesquisar por nome ou SKU
        </button>
        <RouterLink :to="{ name: 'products' }" class="mnav__link">Loja</RouterLink>
        <RouterLink v-if="auth.isLoggedIn" :to="{ name: 'orders' }" class="mnav__link">
          Encomendas
        </RouterLink>
        <RouterLink v-else :to="{ name: 'login' }" class="mnav__link">Entrar</RouterLink>
      </nav>
    </Transition>
    <SearchPanel :open="searchOpen" @close="searchOpen = false" />
  </header>
</template>

<style scoped>
.header {
  position: sticky;
  top: 0;
  z-index: 40;
  background: var(--c-canvas);
  border-bottom: 1px solid var(--c-border);
}
.header__bar {
  display: grid;
  grid-template-columns: 1fr auto 1fr;
  align-items: center;
  height: var(--header-h);
}
.header__left {
  display: flex;
  align-items: center;
}
.header__menu {
  display: none;
  margin-left: calc(var(--s-3) * -1);
}
.header__nav {
  display: flex;
  gap: var(--s-8);
}
.nav-link {
  position: relative;
  display: inline-flex;
  align-items: center;
  min-height: 44px;
  color: var(--c-ink);
}
.nav-link::after {
  content: '';
  position: absolute;
  left: 0;
  right: 0;
  bottom: 10px;
  height: 1px;
  background: currentColor;
  transform: scaleX(0);
  transform-origin: right;
  transition: transform var(--d-slow) var(--ease-out);
}
.nav-link:hover {
  color: var(--c-ink);
}
.nav-link:hover::after,
.nav-link.is-active::after {
  transform: scaleX(1);
  transform-origin: left;
}

/* Wordmark: caixa alta didone + itálico, como um cabeçalho de revista. */
.logo {
  display: inline-flex;
  align-items: center;
  min-height: 44px;
  gap: 0.28em;
  font-family: var(--font-display);
  font-size: 1.5rem;
  line-height: 1;
  color: var(--c-ink);
  white-space: nowrap;
}
.logo:hover {
  color: var(--c-ink);
}
.logo__isla {
  font-weight: 500;
  letter-spacing: 0.08em;
}
.logo__studio {
  font-style: italic;
  font-weight: 400;
  letter-spacing: -0.01em;
}

.header__right {
  display: flex;
  align-items: center;
  justify-content: flex-end;
  gap: var(--s-2);
}
.search-trigger {
  display: inline-flex;
  align-items: center;
  gap: var(--s-2);
  height: 44px;
  padding: 0 var(--s-3);
  margin-right: var(--s-2);
  border: none;
  background: transparent;
  color: var(--c-ink);
  font: inherit;
  font-size: var(--t-label);
  font-weight: 600;
  letter-spacing: 0.14em;
  text-transform: uppercase;
  cursor: pointer;
  transition: color var(--d-fast) var(--ease-std);
}
.search-trigger:hover {
  color: var(--c-accent-ink);
}
.search-trigger svg {
  flex-shrink: 0;
}
.search-trigger__kbd {
  display: grid;
  place-items: center;
  min-width: 20px;
  height: 20px;
  border: 1px solid var(--c-border-strong);
  font-family: var(--font-mono);
  font-size: 0.6875rem;
  letter-spacing: 0;
  color: var(--c-muted);
}

.account-skeleton {
  display: block;
  width: 88px;
  height: 32px;
  margin: 0 var(--s-1);
}

.cart-btn {
  position: relative;
  display: inline-flex;
  align-items: center;
  gap: var(--s-2);
  min-width: 44px;
  height: 44px;
  padding: 0 var(--s-1) 0 var(--s-3);
  border: none;
  background: transparent;
  color: var(--c-ink);
  cursor: pointer;
  transition: color var(--d-fast) var(--ease-std);
}
.cart-btn:hover {
  color: var(--c-accent-ink);
}
.cart-btn__icon {
  display: none;
}
.cart-btn__badge {
  display: grid;
  place-items: center;
  min-width: 22px;
  height: 22px;
  padding: 0 6px;
  border-radius: var(--r-pill);
  background: var(--c-ink);
  color: var(--c-on-ink);
  font-size: 0.6875rem;
  font-weight: 600;
  line-height: 1;
  animation: badge-bump 320ms var(--ease-press);
}
@keyframes badge-bump {
  0% {
    transform: scale(1);
  }
  45% {
    transform: scale(1.3);
  }
  100% {
    transform: scale(1);
  }
}
@media (prefers-reduced-motion: reduce) {
  .cart-btn__badge {
    animation: none;
  }
}

/* Mobile nav */
.mnav {
  display: none;
}
@media (max-width: 900px) {
  .header__menu {
    display: inline-grid;
  }
  .header__nav {
    display: none;
  }
  .header__right {
    gap: 0;
  }
  .logo {
    font-size: 1.25rem;
  }
  .account-skeleton {
    width: 32px;
  }
  .search-trigger {
    width: 44px;
    margin-right: 0;
    padding: 0;
    justify-content: center;
  }
  .search-trigger__label,
  .search-trigger__kbd {
    display: none;
  }
  .cart-btn {
    justify-content: center;
    padding: 0;
  }
  .cart-btn__label {
    display: none;
  }
  .cart-btn__icon {
    display: block;
  }
  .cart-btn__badge {
    position: absolute;
    top: 4px;
    right: 0;
    min-width: 18px;
    height: 18px;
    padding: 0 4px;
    font-size: 0.625rem;
  }
  .mnav {
    display: flex;
    flex-direction: column;
    padding: var(--s-4) var(--gutter) var(--s-8);
    border-top: 1px solid var(--c-border);
    background: var(--c-canvas);
  }
  .mnav__search {
    display: flex;
    align-items: center;
    gap: var(--s-2);
    height: 48px;
    margin-bottom: var(--s-4);
    padding: 0 var(--s-3);
    border: 1px solid var(--c-border-strong);
    background: var(--c-surface);
    color: var(--c-muted);
    font: inherit;
    font-size: var(--t-small);
    text-align: left;
    cursor: pointer;
  }
  .mnav__link {
    display: flex;
    align-items: center;
    min-height: 56px;
    border-bottom: 1px solid var(--c-border);
    font-family: var(--font-display);
    font-size: 1.75rem;
    line-height: 1.1;
    color: var(--c-ink);
  }
}
@media (max-width: 380px) {
  .logo {
    font-size: 1.125rem;
  }
}
.mnav-enter-active,
.mnav-leave-active {
  transition:
    opacity var(--d-base) var(--ease-std),
    transform var(--d-base) var(--ease-std);
}
.mnav-enter-from,
.mnav-leave-to {
  opacity: 0;
  transform: translateY(-8px);
}
</style>
