<script setup lang="ts">
import { computed, nextTick, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ApiError } from '@/api/client'
import { useAuth } from '@/stores/auth'
import GarmentFigure from '@/components/GarmentFigure.vue'

const route = useRoute()
const router = useRouter()
const auth = useAuth()

const DEMO = { username: 'ana', password: 'pass1234' } as const

const PERKS = [
  'Acompanha cada encomenda, do pagamento à entrega',
  'Checkout mais rápido com o teu saco guardado',
  'Avalia as peças que compraste',
] as const

const username = ref('')
const password = ref('')
const showPassword = ref(false)
const loading = ref(false)
const error = ref<string | null>(null)
const passwordInput = ref<HTMLInputElement | null>(null)
const submitBtn = ref<HTMLButtonElement | null>(null)

/** Only same-origin paths are accepted as a return target (no open redirects). */
function safeNext(): string {
  const next = route.query.next
  if (typeof next === 'string' && next.startsWith('/') && !next.startsWith('//')) return next
  return '/products'
}

/** When sent here by a protected page, say so instead of a generic welcome. */
const reason = computed(() => {
  const next = route.query.next
  if (typeof next !== 'string') return null
  if (next.startsWith('/orders/new')) return 'Inicia sessão para finalizares a tua encomenda.'
  if (next.startsWith('/orders')) return 'Inicia sessão para veres as tuas encomendas.'
  return null
})

onMounted(() => {
  if (auth.isLoggedIn) void router.push(safeNext())
})

function fillDemo(): void {
  username.value = DEMO.username
  password.value = DEMO.password
  error.value = null
  // Hand focus to the submit button so Enter signs in straight away.
  submitBtn.value?.focus()
}

async function handleSubmit(): Promise<void> {
  if (loading.value) return
  loading.value = true
  error.value = null
  try {
    await auth.login(username.value.trim(), password.value)
    void router.push(safeNext())
  } catch (e) {
    if (e instanceof ApiError) {
      if (e.status === 401) {
        error.value = 'Utilizador ou palavra-passe incorretos (credenciais inválidas).'
      } else if (e.status === 429) {
        error.value = 'Demasiadas tentativas. Tenta novamente dentro de um minuto.'
      } else {
        error.value = e.message
      }
    } else {
      error.value = 'Sem ligação ao servidor.'
    }
    password.value = ''
    await nextTick()
    passwordInput.value?.focus()
  } finally {
    loading.value = false
  }
}
</script>

<template>
  <div class="login">
    <!-- Editorial side: brand, garments, why sign in -->
    <aside class="login__brand" aria-hidden="true">
      <p class="kicker login__eyebrow">Conta ISLA</p>
      <p class="login__statement">Peças feitas para durar. Encomendas que acompanhas.</p>

      <div class="login__rack">
        <span class="login__garment login__garment--back"><GarmentFigure :seed="3" view="back" /></span>
        <span class="login__garment login__garment--mid"><GarmentFigure :seed="1" /></span>
        <span class="login__garment login__garment--front"><GarmentFigure :seed="0" /></span>
      </div>

      <ul class="login__perks">
        <li v-for="perk in PERKS" :key="perk">
          <svg width="14" height="14" viewBox="0 0 14 14">
            <path d="M2.5 7.5l3 3 6-7" fill="none" stroke="currentColor" stroke-width="1.5" />
          </svg>
          {{ perk }}
        </li>
      </ul>
    </aside>

    <!-- Form side -->
    <section class="login__panel" aria-labelledby="login-title">
      <div class="login__inner">
        <h1 id="login-title" class="login__title">Bem-vindo de volta</h1>
        <p class="login__lede">{{ reason ?? 'Entra com o teu utilizador ISLA.' }}</p>

        <p v-if="error" class="banner banner--error login__error" role="alert">{{ error }}</p>

        <form class="login__form" @submit.prevent="handleSubmit">
          <div class="field">
            <label for="username" class="field__label">Utilizador</label>
            <input
              id="username"
              v-model="username"
              type="text"
              class="input login__input"
              required
              autocomplete="username"
              autocapitalize="off"
              spellcheck="false"
              :aria-invalid="error ? 'true' : 'false'"
            />
          </div>

          <div class="field">
            <label for="password" class="field__label">Palavra-passe</label>
            <div class="password">
              <input
                id="password"
                ref="passwordInput"
                v-model="password"
                :type="showPassword ? 'text' : 'password'"
                class="input login__input password__input"
                required
                autocomplete="current-password"
                :aria-invalid="error ? 'true' : 'false'"
              />
              <button
                type="button"
                class="password__toggle"
                :aria-pressed="showPassword"
                :aria-label="showPassword ? 'Esconder palavra-passe' : 'Mostrar palavra-passe'"
                @click="showPassword = !showPassword"
              >
                {{ showPassword ? 'Esconder' : 'Mostrar' }}
              </button>
            </div>
          </div>

          <button
            ref="submitBtn"
            type="submit"
            class="btn btn--primary btn--lg btn--block"
            :disabled="loading"
            :aria-busy="loading"
          >
            <span v-if="loading" class="spinner" aria-hidden="true" />
            {{ loading ? 'A entrar…' : 'Entrar' }}
          </button>
        </form>

        <div class="demo">
          <div class="demo__text">
            <p class="kicker demo__kicker">Conta de demonstração</p>
            <p class="demo__creds">
              <code class="demo__code">{{ DEMO.username }}</code>
              <span class="demo__sep">/</span>
              <code class="demo__code">{{ DEMO.password }}</code>
            </p>
          </div>
          <button type="button" class="btn btn--ghost demo__fill" @click="fillDemo">Preencher</button>
        </div>
      </div>
    </section>
  </div>
</template>

<style scoped>
.login {
  display: grid;
  grid-template-columns: minmax(0, 1fr) minmax(0, 1fr);
  max-width: var(--w-page);
  min-height: min(720px, calc(100vh - var(--header-h) - 32px));
  margin: var(--s-8) auto 0;
  padding-inline: var(--gutter);
}

/* ---------- Brand side ---------- */
.login__brand {
  position: relative;
  display: flex;
  flex-direction: column;
  padding: var(--s-12);
  overflow: hidden;
  background: var(--c-ink);
  color: var(--c-on-ink);
  border-radius: var(--r-md) 0 0 var(--r-md);
}
.login__eyebrow {
  color: var(--c-on-ink-muted);
}
.login__statement {
  max-width: 14ch;
  margin-top: var(--s-4);
  font-size: clamp(32px, 3.6vw, 48px);
  line-height: 1.02;
  font-weight: 600;
  letter-spacing: -0.035em;
}
.login__rack {
  position: relative;
  flex: 1;
  min-height: 220px;
  margin: var(--s-8) 0;
}
.login__garment {
  position: absolute;
  bottom: 0;
  width: 46%;
  max-width: 240px;
  filter: drop-shadow(0 24px 32px rgb(0 0 0 / 0.35));
}
.login__garment--back {
  left: 4%;
  bottom: 14%;
  opacity: 0.45;
  transform: rotate(-8deg);
}
.login__garment--mid {
  left: 30%;
  bottom: 6%;
  opacity: 0.75;
  transform: rotate(5deg);
}
.login__garment--front {
  left: 52%;
  bottom: 0;
}
.login__perks {
  list-style: none;
  display: grid;
  gap: var(--s-3);
  padding-top: var(--s-6);
  border-top: 1px solid var(--c-on-ink-rule);
  font-size: 14px;
  line-height: 20px;
  color: var(--c-on-ink-muted);
}
.login__perks li {
  display: flex;
  align-items: flex-start;
  gap: var(--s-3);
}
.login__perks svg {
  flex-shrink: 0;
  margin-top: 3px;
  color: var(--c-on-ink);
}

/* ---------- Form side ---------- */
.login__panel {
  display: grid;
  place-items: center;
  padding: var(--s-12) var(--s-8);
  background: var(--c-surface);
  border: 1px solid var(--c-border);
  border-left: none;
  border-radius: 0 var(--r-md) var(--r-md) 0;
}
.login__inner {
  width: 100%;
  max-width: 380px;
}
.login__title {
  font-size: clamp(28px, 3vw, 36px);
  line-height: 1.1;
  letter-spacing: -0.03em;
}
.login__lede {
  margin-top: var(--s-2);
  font-size: 14px;
  line-height: 22px;
  color: var(--c-muted);
}
.login__error {
  margin-top: var(--s-6);
}
.login__form {
  display: flex;
  flex-direction: column;
  gap: var(--s-5);
  margin-top: var(--s-8);
}
.login__input {
  height: 52px;
  padding: 0 var(--s-4);
}
.login__form .btn {
  margin-top: var(--s-2);
}

.password {
  position: relative;
}
.password__input {
  padding-right: 88px;
}
.password__toggle {
  position: absolute;
  top: 50%;
  right: var(--s-2);
  transform: translateY(-50%);
  height: 36px;
  padding: 0 var(--s-3);
  border: none;
  border-radius: var(--r-sm);
  background: none;
  font: inherit;
  font-size: 12px;
  font-weight: 600;
  letter-spacing: 0.04em;
  color: var(--c-muted);
  cursor: pointer;
}
.password__toggle:hover {
  background: var(--c-sunken);
  color: var(--c-ink);
}

.spinner {
  width: 14px;
  height: 14px;
  border: 1.5px solid rgb(255 255 255 / 0.3);
  border-top-color: var(--c-on-ink);
  border-radius: 50%;
  animation: spin 700ms linear infinite;
}
@keyframes spin {
  to {
    transform: rotate(360deg);
  }
}

/* Demo credentials */
.demo {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: var(--s-4);
  margin-top: var(--s-8);
  padding: var(--s-4);
  border: 1px dashed var(--c-border-strong);
  border-radius: var(--r-md);
}
.demo__kicker {
  color: var(--c-muted);
}
.demo__creds {
  display: flex;
  align-items: center;
  gap: var(--s-2);
  margin-top: var(--s-1);
}
.demo__code {
  font-family: var(--font-mono);
  font-size: 13px;
  color: var(--c-ink);
}
.demo__sep {
  color: var(--c-faint);
}
.demo__fill {
  height: 36px;
  padding: 0 var(--s-4);
  font-size: 13px;
}

/* ---------- Responsive ---------- */
@media (max-width: 900px) {
  .login {
    grid-template-columns: 1fr;
    min-height: 0;
    margin-top: var(--s-6);
  }
  .login__brand {
    padding: var(--s-8);
    border-radius: var(--r-md) var(--r-md) 0 0;
  }
  .login__rack,
  .login__perks {
    display: none;
  }
  .login__statement {
    max-width: 20ch;
    font-size: 28px;
  }
  .login__panel {
    padding: var(--s-8) var(--s-6);
    border-left: 1px solid var(--c-border);
    border-top: none;
    border-radius: 0 0 var(--r-md) var(--r-md);
  }
}
@media (max-width: 640px) {
  .login {
    padding-inline: 0;
    margin-top: 0;
  }
  .login__brand,
  .login__panel {
    border-radius: 0;
  }
  .login__panel {
    border-inline: none;
  }
}
@media (prefers-reduced-motion: reduce) {
  .spinner {
    animation: none;
  }
}
</style>
