<script setup lang="ts">
import { ref, toRef, useId } from 'vue'
import { useOverlay } from '@/composables/useOverlay'

const props = withDefaults(
  defineProps<{
    open: boolean
    title: string
    width?: number
  }>(),
  { width: 640 },
)

const emit = defineEmits<{ close: [] }>()

const panel = ref<HTMLElement | null>(null)
const closeBtn = ref<HTMLElement | null>(null)
const titleId = `modal-title-${useId()}`

useOverlay(toRef(props, 'open'), {
  onClose: () => emit('close'),
  container: panel,
  initialFocus: closeBtn,
})
</script>

<template>
  <Teleport to="body">
    <Transition name="modal">
      <div v-if="open" class="modal">
        <div class="modal__scrim" aria-hidden="true" @click="emit('close')" />
        <div
          ref="panel"
          class="modal__panel"
          role="dialog"
          aria-modal="true"
          :aria-labelledby="titleId"
          :style="{ '--modal-w': `${width}px` }"
          tabindex="-1"
        >
          <header class="modal__header">
            <h2 :id="titleId" class="modal__title">{{ title }}</h2>
            <div class="modal__actions">
              <slot name="actions" />
              <button
                ref="closeBtn"
                type="button"
                class="icon-btn"
                aria-label="Fechar"
                @click="emit('close')"
              >
                <svg width="16" height="16" viewBox="0 0 16 16" aria-hidden="true">
                  <path d="M3 3l10 10M13 3L3 13" stroke="currentColor" stroke-width="1.5" />
                </svg>
              </button>
            </div>
          </header>
          <div class="modal__body" data-lenis-prevent>
            <slot />
          </div>
        </div>
      </div>
    </Transition>
  </Teleport>
</template>

<style scoped>
.modal {
  position: fixed;
  inset: 0;
  z-index: 60;
  display: grid;
  place-items: center;
  padding: var(--s-6);
}
.modal__scrim {
  position: absolute;
  inset: 0;
  background: var(--c-scrim);
  backdrop-filter: blur(4px);
  -webkit-backdrop-filter: blur(4px);
}
.modal__panel {
  position: relative;
  display: flex;
  flex-direction: column;
  width: min(var(--modal-w), 100%);
  max-height: min(85vh, 760px);
  background: var(--c-surface);
  border-radius: var(--r-md);
  box-shadow: var(--e-overlay);
}
.modal__panel:focus {
  outline: none;
}
.modal__header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: var(--s-4);
  padding: var(--s-3) var(--s-3) var(--s-3) var(--s-6);
  border-bottom: 1px solid var(--c-border);
}
.modal__title {
  font-size: 18px;
  line-height: 26px;
  letter-spacing: -0.01em;
}
.modal__actions {
  display: flex;
  align-items: center;
  gap: var(--s-3);
}
.modal__body {
  overflow-y: auto;
  overscroll-behavior: contain;
  padding: var(--s-6);
}

/* Enter / leave */
.modal-enter-active .modal__scrim {
  transition: opacity var(--d-base) var(--ease-std);
}
.modal-enter-active .modal__panel {
  transition:
    opacity var(--d-slow) var(--ease-out),
    transform var(--d-slow) var(--ease-out);
}
.modal-leave-active .modal__scrim,
.modal-leave-active .modal__panel {
  transition:
    opacity var(--d-exit) var(--ease-in),
    transform var(--d-exit) var(--ease-in);
}
.modal-enter-active,
.modal-leave-active {
  transition: opacity var(--d-slow);
}
.modal-enter-from .modal__scrim,
.modal-leave-to .modal__scrim {
  opacity: 0;
}
.modal-enter-from .modal__panel,
.modal-leave-to .modal__panel {
  opacity: 0;
  transform: translateY(12px) scale(0.98);
}

/* Bottom sheet on small screens */
@media (max-width: 640px) {
  .modal {
    place-items: end stretch;
    padding: 0;
  }
  .modal__panel {
    width: 100%;
    max-height: 85vh;
    border-radius: var(--r-md) var(--r-md) 0 0;
  }
  .modal-enter-from .modal__panel,
  .modal-leave-to .modal__panel {
    transform: translateY(100%);
  }
}
</style>
