<script setup lang="ts">
import { ref, toRef, useId } from 'vue'
import { useOverlay } from '@/composables/useOverlay'

const props = withDefaults(
  defineProps<{
    open: boolean
    title: string
    confirmLabel?: string
    cancelLabel?: string
    /** `danger` styles the confirm button as destructive. */
    tone?: 'default' | 'danger'
  }>(),
  { confirmLabel: 'Confirmar', cancelLabel: 'Cancelar', tone: 'default' },
)

const emit = defineEmits<{ confirm: []; cancel: [] }>()

const panel = ref<HTMLElement | null>(null)
const cancelBtn = ref<HTMLElement | null>(null)
const titleId = `confirm-title-${useId()}`
const descId = `confirm-desc-${useId()}`

/* Focus starts on Cancel: the safe choice is the default for destructive actions. */
useOverlay(toRef(props, 'open'), {
  onClose: () => emit('cancel'),
  container: panel,
  initialFocus: cancelBtn,
})
</script>

<template>
  <Teleport to="body">
    <Transition name="confirm">
      <div v-if="open" class="confirm">
        <div class="confirm__scrim" aria-hidden="true" @click="emit('cancel')" />
        <div
          ref="panel"
          class="confirm__panel"
          role="alertdialog"
          aria-modal="true"
          :aria-labelledby="titleId"
          :aria-describedby="descId"
        >
          <header class="confirm__header">
            <h2 :id="titleId" class="confirm__title">{{ title }}</h2>
            <button type="button" class="icon-btn" aria-label="Fechar" @click="emit('cancel')">
              <svg width="16" height="16" viewBox="0 0 16 16" aria-hidden="true">
                <path d="M3 3l10 10M13 3L3 13" stroke="currentColor" stroke-width="1.5" />
              </svg>
            </button>
          </header>

          <div :id="descId" class="confirm__body">
            <slot />
          </div>

          <footer class="confirm__actions">
            <button ref="cancelBtn" type="button" class="btn btn--ghost btn--lg" @click="emit('cancel')">
              {{ cancelLabel }}
            </button>
            <button
              type="button"
              class="btn btn--lg"
              :class="tone === 'danger' ? 'confirm__danger' : 'btn--primary'"
              @click="emit('confirm')"
            >
              {{ confirmLabel }}
            </button>
          </footer>
        </div>
      </div>
    </Transition>
  </Teleport>
</template>

<style scoped>
.confirm {
  position: fixed;
  inset: 0;
  z-index: 65;
  display: grid;
  place-items: center;
  padding: var(--s-6);
}
.confirm__scrim {
  position: absolute;
  inset: 0;
  background: var(--c-scrim);
  backdrop-filter: blur(4px);
  -webkit-backdrop-filter: blur(4px);
}
.confirm__panel {
  position: relative;
  width: min(480px, 100%);
  background: var(--c-surface);
  border-radius: var(--r-md);
  box-shadow: var(--e-overlay);
}
.confirm__header {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: var(--s-4);
  padding: var(--s-6) var(--s-3) 0 var(--s-6);
}
.confirm__title {
  padding-top: var(--s-2);
  font-size: 20px;
  line-height: 28px;
  letter-spacing: -0.015em;
}
.confirm__body {
  padding: var(--s-3) var(--s-6) var(--s-6);
  font-size: 14px;
  line-height: 22px;
  color: var(--c-ink-2);
}
.confirm__actions {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: var(--s-3);
  padding: 0 var(--s-6) var(--s-6);
}
.confirm__danger {
  background: var(--c-negative);
  color: var(--c-on-ink);
}
.confirm__danger:hover:not(:disabled) {
  background: var(--c-ink);
  color: var(--c-on-ink);
}

.confirm-enter-active,
.confirm-leave-active {
  transition: opacity var(--d-slow);
}
.confirm-enter-active .confirm__scrim {
  transition: opacity var(--d-base) var(--ease-std);
}
.confirm-enter-active .confirm__panel {
  transition:
    opacity var(--d-slow) var(--ease-out),
    transform var(--d-slow) var(--ease-out);
}
.confirm-leave-active .confirm__scrim,
.confirm-leave-active .confirm__panel {
  transition:
    opacity var(--d-exit) var(--ease-in),
    transform var(--d-exit) var(--ease-in);
}
.confirm-enter-from .confirm__scrim,
.confirm-leave-to .confirm__scrim {
  opacity: 0;
}
.confirm-enter-from .confirm__panel,
.confirm-leave-to .confirm__panel {
  opacity: 0;
  transform: translateY(12px) scale(0.98);
}

@media (max-width: 640px) {
  .confirm {
    place-items: end stretch;
    padding: 0;
  }
  .confirm__panel {
    width: 100%;
    border-radius: var(--r-md) var(--r-md) 0 0;
  }
  .confirm__actions {
    grid-template-columns: 1fr;
  }
  .confirm__actions .btn:last-child {
    order: -1;
  }
}
</style>
