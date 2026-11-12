<script setup lang="ts">
import { ref, useId } from 'vue'

const STORAGE_KEY = 'isla.newsletter.v1'
const COUPON = 'BEMVINDO10'
const EMAIL_RE = /^[^\s@]+@[^\s@]+\.[^\s@]+$/

function readSubscribed(): boolean {
  try {
    return window.localStorage.getItem(STORAGE_KEY) === 'true'
  } catch {
    return false
  }
}

const inputId = `nl-${useId()}`
const errorId = `${inputId}-error`
const email = ref('')
const error = ref<string | null>(null)
const subscribed = ref(typeof window !== 'undefined' && readSubscribed())
const copied = ref(false)
const codeEl = ref<HTMLElement | null>(null)

function submit(): void {
  const value = email.value.trim()
  if (!value) {
    error.value = 'Indica o teu email.'
    return
  }
  if (!EMAIL_RE.test(value)) {
    error.value = 'Este email não parece válido.'
    return
  }
  error.value = null
  subscribed.value = true
  try {
    window.localStorage.setItem(STORAGE_KEY, 'true')
  } catch {
    // Success state still shows for this visit.
  }
}

async function copy(): Promise<void> {
  try {
    await navigator.clipboard.writeText(COUPON)
    copied.value = true
    setTimeout(() => (copied.value = false), 2000)
  } catch {
    const node = codeEl.value
    const selection = window.getSelection()
    if (node && selection) {
      const range = document.createRange()
      range.selectNodeContents(node)
      selection.removeAllRanges()
      selection.addRange(range)
    }
  }
}
</script>

<template>
  <div class="nl">
    <p class="kicker nl__kicker">Newsletter</p>
    <h3 class="nl__title">10% na primeira encomenda</h3>

    <div v-if="subscribed" class="nl__done" role="status">
      <p>Obrigado. O teu cupão:</p>
      <div class="nl__code">
        <code ref="codeEl" class="mono">{{ COUPON }}</code>
        <button type="button" class="nl__copy" @click="copy">
          {{ copied ? 'Copiado' : 'Copiar' }}
        </button>
      </div>
    </div>

    <form v-else class="nl__form" novalidate @submit.prevent="submit">
      <p class="nl__lede">Regista-te e recebe o cupão {{ COUPON }}.</p>
      <label :for="inputId" class="sr-only">Email</label>
      <div class="nl__row">
        <input
          :id="inputId"
          v-model="email"
          type="email"
          inputmode="email"
          autocomplete="email"
          placeholder="o.teu@email.pt"
          class="nl__input"
          :aria-invalid="error ? 'true' : 'false'"
          :aria-describedby="error ? errorId : undefined"
        />
        <button type="submit" class="nl__submit">Subscrever</button>
      </div>
      <p v-if="error" :id="errorId" class="nl__error" role="alert">{{ error }}</p>
    </form>
  </div>
</template>

<style scoped>
.nl__kicker {
  color: var(--c-on-ink-muted);
  margin-bottom: var(--s-3);
}
.nl__title {
  color: var(--c-on-ink);
  font-size: 18px;
  line-height: 26px;
  letter-spacing: -0.01em;
}
.nl__lede,
.nl__done p {
  margin-top: var(--s-2);
  font-size: 13px;
  line-height: 20px;
  color: var(--c-on-ink-muted);
}
.nl__row {
  display: flex;
  align-items: stretch;
  margin-top: var(--s-4);
  border-bottom: 1px solid var(--c-on-ink);
}
.nl__input {
  flex: 1;
  min-width: 0;
  height: 44px;
  border: none;
  background: transparent;
  color: var(--c-on-ink);
  font: inherit;
  font-size: 14px;
}
.nl__input::placeholder {
  color: var(--c-on-ink-muted);
}
.nl__input:focus {
  outline: none;
}
.nl__row:focus-within {
  border-bottom-color: var(--c-on-ink);
  box-shadow: 0 1px 0 var(--c-on-ink);
}
.nl__submit,
.nl__copy {
  border: none;
  background: none;
  color: var(--c-on-ink);
  font: inherit;
  font-size: 11px;
  font-weight: 600;
  letter-spacing: 0.14em;
  text-transform: uppercase;
  cursor: pointer;
  padding: 0 0 0 var(--s-3);
}
.nl__submit:hover,
.nl__copy:hover {
  text-decoration: underline;
  text-underline-offset: 4px;
}
.nl__error {
  margin-top: var(--s-2);
  font-size: 13px;
  color: var(--c-negative-tint);
}
.nl__code {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-top: var(--s-3);
  padding: var(--s-3) var(--s-4);
  border: 1px dashed var(--c-on-ink-muted);
  border-radius: var(--r-md);
}
.nl__code code {
  color: var(--c-on-ink);
  font-size: 14px;
  letter-spacing: 0.16em;
}
</style>
