<script setup lang="ts">
import { useToastStore, type Toast } from '@/stores/toast'

const store = useToastStore()

function runAction(toast: Toast): void {
  toast.action?.run()
  store.dismiss(toast.id)
}
</script>

<template>
  <Teleport to="body">
    <!-- Polite live region: screen readers announce each toast without stealing focus. -->
    <div class="toasts" role="region" aria-label="Notificações">
      <TransitionGroup name="toast" tag="ol" class="toasts__list" aria-live="polite">
        <li
          v-for="t in store.toasts"
          :key="t.id"
          class="toast"
          :class="`toast--${t.tone}`"
          :role="t.tone === 'error' ? 'alert' : 'status'"
        >
          <span class="toast__icon" aria-hidden="true">
            <svg v-if="t.tone === 'success'" width="12" height="12" viewBox="0 0 12 12">
              <path d="M2.5 6.5l2.2 2.2 4.8-5.4" fill="none" stroke="currentColor" stroke-width="1.8" />
            </svg>
            <svg v-else-if="t.tone === 'error'" width="12" height="12" viewBox="0 0 12 12">
              <path d="M6 2.5v4.2M6 8.6v.9" stroke="currentColor" stroke-width="1.8" />
            </svg>
            <svg v-else width="12" height="12" viewBox="0 0 12 12">
              <path d="M6 5.2v4M6 2.6v.9" stroke="currentColor" stroke-width="1.8" />
            </svg>
          </span>

          <div class="toast__body">
            <p class="toast__title">{{ t.title }}</p>
            <p v-if="t.message" class="toast__message">{{ t.message }}</p>
            <button v-if="t.action" type="button" class="toast__action" @click="runAction(t)">
              {{ t.action.label }}
            </button>
          </div>

          <button
            type="button"
            class="toast__close"
            aria-label="Fechar notificação"
            @click="store.dismiss(t.id)"
          >
            <svg width="12" height="12" viewBox="0 0 12 12" aria-hidden="true">
              <path d="M2 2l8 8M10 2l-8 8" stroke="currentColor" stroke-width="1.5" />
            </svg>
          </button>

          <!-- Countdown: pauses while hovered/focused; dismisses when it ends. -->
          <span
            v-if="t.duration > 0"
            class="toast__timer"
            :style="{ animationDuration: `${t.duration}ms` }"
            aria-hidden="true"
            @animationend="store.dismiss(t.id)"
          />
        </li>
      </TransitionGroup>
    </div>
  </Teleport>
</template>

<style scoped>
.toasts {
  position: fixed;
  top: calc(var(--header-h) + var(--s-4));
  right: var(--gutter);
  z-index: 70;
  width: min(380px, calc(100vw - 2 * var(--gutter)));
  pointer-events: none;
}
.toasts__list {
  list-style: none;
  display: flex;
  flex-direction: column;
  gap: var(--s-2);
}

.toast {
  position: relative;
  display: grid;
  grid-template-columns: auto 1fr auto;
  align-items: start;
  gap: var(--s-3);
  padding: var(--s-4) var(--s-3) var(--s-4) var(--s-4);
  overflow: hidden;
  background: var(--c-ink);
  color: var(--c-on-ink);
  border-radius: var(--r-md);
  box-shadow: var(--e-overlay);
  pointer-events: auto;
}

.toast__icon {
  display: grid;
  place-items: center;
  width: 20px;
  height: 20px;
  margin-top: 1px;
  border-radius: 50%;
  color: var(--c-ink);
}
.toast--success .toast__icon {
  background: var(--c-positive-tint);
  color: var(--c-positive);
}
.toast--error .toast__icon {
  background: var(--c-negative-tint);
  color: var(--c-negative);
}
.toast--info .toast__icon {
  background: var(--c-info-tint);
  color: var(--c-info);
}

.toast__body {
  min-width: 0;
}
.toast__title {
  font-size: 14px;
  line-height: 20px;
  font-weight: 600;
}
.toast__message {
  margin-top: 2px;
  overflow: hidden;
  font-size: 13px;
  line-height: 20px;
  color: var(--c-on-ink-muted);
  text-overflow: ellipsis;
  white-space: nowrap;
}
.toast__action {
  margin-top: var(--s-2);
  padding: 0;
  border: none;
  background: none;
  color: var(--c-on-ink);
  font: inherit;
  font-size: 12px;
  font-weight: 600;
  letter-spacing: 0.08em;
  text-transform: uppercase;
  text-decoration: underline;
  text-underline-offset: 4px;
  cursor: pointer;
}
.toast__close {
  display: grid;
  place-items: center;
  width: 28px;
  height: 28px;
  margin: -4px -2px 0 0;
  border: none;
  border-radius: var(--r-sm);
  background: transparent;
  color: var(--c-on-ink-muted);
  cursor: pointer;
}
.toast__close:hover {
  background: var(--c-on-ink-wash);
  color: var(--c-on-ink);
}

.toast__timer {
  position: absolute;
  left: 0;
  right: 0;
  bottom: 0;
  height: 3px;
  transform-origin: left;
  animation-name: toast-countdown;
  animation-timing-function: linear;
  animation-fill-mode: forwards;
}
.toast--success .toast__timer {
  background: var(--c-positive);
}
.toast--error .toast__timer {
  background: var(--c-negative);
}
.toast--info .toast__timer {
  background: var(--c-accent);
}
.toast:hover .toast__timer,
.toast:focus-within .toast__timer {
  animation-play-state: paused;
}
@keyframes toast-countdown {
  from {
    transform: scaleX(1);
  }
  to {
    transform: scaleX(0);
  }
}

/* Enter from the right, leave by fading; siblings slide into place. */
.toast-enter-active {
  transition:
    opacity var(--d-slow) var(--ease-out),
    transform var(--d-slow) var(--ease-out);
}
.toast-leave-active {
  position: absolute;
  width: 100%;
  transition:
    opacity var(--d-exit) var(--ease-in),
    transform var(--d-exit) var(--ease-in);
}
.toast-enter-from {
  opacity: 0;
  transform: translateX(24px);
}
.toast-leave-to {
  opacity: 0;
  transform: scale(0.96);
}
.toast-move {
  transition: transform var(--d-base) var(--ease-std);
}

@media (max-width: 640px) {
  .toasts {
    top: auto;
    bottom: var(--s-4);
  }
  .toast-enter-from {
    transform: translateY(16px);
  }
}
@media (prefers-reduced-motion: reduce) {
  /* The bar stays (it shows time left) but toasts don't slide. */
  .toast-enter-from,
  .toast-leave-to {
    transform: none;
  }
}
</style>
