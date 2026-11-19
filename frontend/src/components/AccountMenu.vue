<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, ref, useId, watch } from 'vue'
import { RouterLink, useRoute, useRouter } from 'vue-router'
import { useAuth } from '@/stores/auth'

const auth = useAuth()
const route = useRoute()
const router = useRouter()

const open = ref(false)
const root = ref<HTMLElement | null>(null)
const trigger = ref<HTMLButtonElement | null>(null)
const menu = ref<HTMLElement | null>(null)
const menuId = `account-menu-${useId()}`

const username = computed(() => auth.user?.username ?? '')
const initial = computed(() => username.value.charAt(0).toUpperCase() || '?')

function items(): HTMLElement[] {
  return Array.from(menu.value?.querySelectorAll<HTMLElement>('[role="menuitem"]') ?? [])
}

async function show(focus: 'first' | 'last' | null = 'first'): Promise<void> {
  open.value = true
  await nextTick()
  if (focus === 'first') items()[0]?.focus()
  if (focus === 'last') items().at(-1)?.focus()
}

function hide(returnFocus = true): void {
  if (!open.value) return
  open.value = false
  if (returnFocus) trigger.value?.focus()
}

function toggle(): void {
  if (open.value) hide()
  else void show(null)
}

/** WAI-ARIA menu button pattern: arrows move, Home/End jump, Esc/Tab close. */
function onMenuKey(e: KeyboardEvent): void {
  const list = items()
  const i = list.indexOf(document.activeElement as HTMLElement)
  switch (e.key) {
    case 'ArrowDown':
      e.preventDefault()
      list[(i + 1) % list.length]?.focus()
      break
    case 'ArrowUp':
      e.preventDefault()
      list[(i - 1 + list.length) % list.length]?.focus()
      break
    case 'Home':
      e.preventDefault()
      list[0]?.focus()
      break
    case 'End':
      e.preventDefault()
      list.at(-1)?.focus()
      break
    case 'Escape':
      e.preventDefault()
      hide()
      break
    case 'Tab':
      hide(false)
      break
  }
}

function onTriggerKey(e: KeyboardEvent): void {
  if (e.key === 'ArrowDown') {
    e.preventDefault()
    void show('first')
  } else if (e.key === 'ArrowUp') {
    e.preventDefault()
    void show('last')
  }
}

function onDocumentPointer(e: PointerEvent): void {
  if (root.value && !root.value.contains(e.target as Node)) hide(false)
}

watch(open, (isOpen) => {
  if (isOpen) document.addEventListener('pointerdown', onDocumentPointer)
  else document.removeEventListener('pointerdown', onDocumentPointer)
})
onBeforeUnmount(() => document.removeEventListener('pointerdown', onDocumentPointer))

watch(
  () => route.fullPath,
  () => hide(false),
)

async function logout(): Promise<void> {
  hide(false)
  await auth.logout()
  void router.push({ name: 'login' })
}
</script>

<template>
  <div ref="root" class="account">
    <template v-if="auth.isLoggedIn">
      <button
        ref="trigger"
        type="button"
        class="account__trigger"
        aria-haspopup="menu"
        :aria-expanded="open"
        :aria-controls="menuId"
        :aria-label="`Conta de ${username}`"
        @click="toggle"
        @keydown="onTriggerKey"
      >
        <span class="account__avatar" aria-hidden="true">{{ initial }}</span>
        <span class="account__name">{{ username }}</span>
        <svg class="account__chevron" width="10" height="10" viewBox="0 0 10 10" aria-hidden="true">
          <path d="M2 3.5L5 6.5l3-3" fill="none" stroke="currentColor" stroke-width="1.5" />
        </svg>
      </button>

      <Transition name="menu">
        <div
          v-if="open"
          :id="menuId"
          ref="menu"
          class="menu"
          role="menu"
          :aria-label="`Conta de ${username}`"
          @keydown="onMenuKey"
        >
          <div class="menu__head">
            <span class="account__avatar account__avatar--lg" aria-hidden="true">{{ initial }}</span>
            <div class="menu__who">
              <p class="menu__hello">Olá, {{ username }}</p>
              <p v-if="auth.isGestor" class="menu__role micro">Gestor</p>
              <p v-else class="menu__role-text">Cliente ISLA</p>
            </div>
          </div>

          <div class="menu__group" role="none">
            <RouterLink
              :to="{ name: 'orders' }"
              class="menu__item"
              role="menuitem"
              tabindex="-1"
              @click="hide(false)"
            >
              <svg width="16" height="16" viewBox="0 0 16 16" aria-hidden="true">
                <path d="M2.5 4.5L8 2l5.5 2.5v7L8 14l-5.5-2.5zM2.5 4.5L8 7l5.5-2.5M8 7v7" fill="none" stroke="currentColor" stroke-width="1.3" stroke-linejoin="round" />
              </svg>
              As minhas encomendas
            </RouterLink>
            <RouterLink
              v-if="!auth.isGestor"
              :to="{ name: 'minhas-avaliacoes' }"
              class="menu__item"
              role="menuitem"
              tabindex="-1"
              @click="hide(false)"
            >
              <svg width="16" height="16" viewBox="0 0 16 16" aria-hidden="true">
                <path d="M8 2l1.8 3.6L14 6.4l-3 2.9.7 4.1L8 11.4l-3.7 1.9.7-4.1-3-2.9 4.2-.8z" fill="none" stroke="currentColor" stroke-width="1.3" stroke-linejoin="round" />
              </svg>
              As minhas avaliações
            </RouterLink>
            <!-- Só gestores. A interface esconde; a API continua a recusar (403). -->
            <RouterLink
              v-if="auth.isGestor"
              :to="{ name: 'gestao-cupoes' }"
              class="menu__item"
              role="menuitem"
              tabindex="-1"
              @click="hide(false)"
            >
              <svg width="16" height="16" viewBox="0 0 16 16" aria-hidden="true">
                <path d="M2.5 5.5V3.5h11v2a2 2 0 000 4v2h-11v-2a2 2 0 000-4zM6.5 6.5l3 3M9.5 6.5l-3 3" fill="none" stroke="currentColor" stroke-width="1.3" stroke-linejoin="round" />
              </svg>
              Gestão de cupões
            </RouterLink>
          </div>

          <div class="menu__group" role="none">
            <button
              type="button"
              class="menu__item menu__item--danger"
              role="menuitem"
              tabindex="-1"
              @click="logout"
            >
              <svg width="16" height="16" viewBox="0 0 16 16" aria-hidden="true">
                <path d="M6 2.5H3.5v11H6M10.5 5l3 3-3 3M13.5 8H6" fill="none" stroke="currentColor" stroke-width="1.3" />
              </svg>
              Terminar sessão
            </button>
          </div>
        </div>
      </Transition>
    </template>

    <RouterLink v-else :to="{ name: 'login' }" class="account__login">
      <svg width="18" height="18" viewBox="0 0 18 18" aria-hidden="true">
        <circle cx="9" cy="6" r="3.2" fill="none" stroke="currentColor" stroke-width="1.5" />
        <path d="M2.8 15.5c.9-3 3.3-4.5 6.2-4.5s5.3 1.5 6.2 4.5" fill="none" stroke="currentColor" stroke-width="1.5" />
      </svg>
      <span class="account__login-label">Entrar</span>
    </RouterLink>
  </div>
</template>

<style scoped>
.account {
  position: relative;
}

/* ---------- Trigger ---------- */
.account__trigger {
  display: inline-flex;
  align-items: center;
  gap: var(--s-2);
  height: 40px;
  padding: 0 var(--s-2) 0 var(--s-1);
  border: 1px solid transparent;
  border-radius: 20px;
  background: transparent;
  color: var(--c-ink);
  font: inherit;
  cursor: pointer;
  transition:
    background-color var(--d-fast) var(--ease-std),
    border-color var(--d-fast) var(--ease-std);
}
.account__trigger:hover,
.account__trigger[aria-expanded='true'] {
  background: var(--c-sunken);
  border-color: var(--c-border);
}
.account__avatar {
  display: grid;
  place-items: center;
  width: 32px;
  height: 32px;
  border-radius: 50%;
  background: var(--c-ink);
  color: var(--c-on-ink);
  font-size: 13px;
  font-weight: 600;
  line-height: 1;
}
.account__avatar--lg {
  width: 40px;
  height: 40px;
  font-size: 16px;
}
.account__name {
  max-width: 12ch;
  overflow: hidden;
  font-size: 13px;
  font-weight: 500;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.account__chevron {
  color: var(--c-muted);
  transition: transform var(--d-base) var(--ease-std);
}
.account__trigger[aria-expanded='true'] .account__chevron {
  transform: rotate(180deg);
}

/* ---------- Logged out ---------- */
.account__login {
  display: inline-flex;
  align-items: center;
  gap: var(--s-2);
  height: 40px;
  padding: 0 var(--s-3);
  border-radius: 20px;
  color: var(--c-ink);
  font-size: 13px;
  font-weight: 500;
  transition: background-color var(--d-fast) var(--ease-std);
}
.account__login:hover {
  background: var(--c-sunken);
  color: var(--c-ink);
}

/* ---------- Menu ---------- */
.menu {
  position: absolute;
  top: calc(100% + var(--s-2));
  right: 0;
  z-index: 45;
  width: 248px;
  padding: var(--s-2);
  background: var(--c-surface);
  border: 1px solid var(--c-border);
  border-radius: var(--r-md);
  box-shadow: var(--e-overlay);
  transform-origin: top right;
}
.menu__head {
  display: flex;
  align-items: center;
  gap: var(--s-3);
  padding: var(--s-3) var(--s-2) var(--s-4);
}
.menu__who {
  min-width: 0;
}
.menu__hello {
  overflow: hidden;
  font-size: 14px;
  font-weight: 600;
  line-height: 20px;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.menu__role {
  display: inline-block;
  margin-top: 2px;
  padding: 2px var(--s-2);
  border-radius: var(--r-sm);
  background: var(--c-ink);
  color: var(--c-on-ink);
}
.menu__role-text {
  font-size: 12px;
  color: var(--c-muted);
}
.menu__group {
  display: flex;
  flex-direction: column;
  padding: var(--s-1) 0;
  border-top: 1px solid var(--c-border);
}
.menu__item {
  display: flex;
  align-items: center;
  gap: var(--s-3);
  width: 100%;
  height: 40px;
  padding: 0 var(--s-2);
  border: none;
  border-radius: var(--r-sm);
  background: none;
  color: var(--c-ink);
  font: inherit;
  font-size: 14px;
  text-align: left;
  cursor: pointer;
}
.menu__item svg {
  flex-shrink: 0;
  color: var(--c-muted);
}
.menu__item:hover,
.menu__item:focus-visible {
  background: var(--c-sunken);
  color: var(--c-ink);
  outline: none;
}
.menu__item--danger:hover,
.menu__item--danger:focus-visible,
.menu__item--danger:hover svg,
.menu__item--danger:focus-visible svg {
  color: var(--c-ruby);
}

.menu-enter-active {
  transition:
    opacity var(--d-base) var(--ease-out),
    transform var(--d-base) var(--ease-out);
}
.menu-leave-active {
  transition:
    opacity var(--d-fast) var(--ease-in),
    transform var(--d-fast) var(--ease-in);
}
.menu-enter-from,
.menu-leave-to {
  opacity: 0;
  transform: translateY(-4px) scale(0.98);
}

@media (max-width: 900px) {
  .account__name,
  .account__chevron,
  .account__login-label {
    display: none;
  }
  .account__trigger {
    padding: 0 var(--s-1);
  }
}
</style>
