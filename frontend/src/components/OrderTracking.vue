<script setup lang="ts">
import { computed } from 'vue'
import type { OrderTrackingStep } from '@/utils/orderTracking'

const props = withDefaults(
  defineProps<{
    steps?: OrderTrackingStep[]
    className?: string
    emptyText?: string
    /** Renders the last completed step as a terminal failure (cancelled orders). */
    failed?: boolean
  }>(),
  {
    steps: () => [],
    className: '',
    emptyText: 'This order has no tracking information.',
    failed: false,
  },
)

/** First step not yet completed: the one the order is waiting on. */
const currentIndex = computed(() => props.steps.findIndex((s) => !s.isCompleted))
</script>

<template>
  <div class="order-tracking" :class="className">
    <ol v-if="steps && steps.length > 0" class="tracking-steps">
      <li
        v-for="(step, index) in steps"
        :key="index"
        class="tracking-step"
        :class="{
          current: index === currentIndex,
          failed: failed && index === steps.length - 1,
        }"
        :data-testid="`step-${index}`"
        :aria-current="index === currentIndex ? 'step' : undefined"
      >
        <div class="tracking-indicator">
          <!-- CheckCircle2 when completed -->
          <svg
            v-if="step.isCompleted"
            class="tracking-icon completed"
            viewBox="0 0 24 24"
            fill="none"
            stroke="currentColor"
            stroke-width="2"
            stroke-linecap="round"
            stroke-linejoin="round"
            aria-hidden="true"
          >
            <circle cx="12" cy="12" r="10" />
            <path v-if="failed && index === steps.length - 1" d="m15 9-6 6M9 9l6 6" />
            <path v-else d="m9 12 2 2 4-4" />
          </svg>

          <!-- Circle when not completed -->
          <svg
            v-else
            class="tracking-icon pending"
            viewBox="0 0 24 24"
            fill="none"
            stroke="currentColor"
            stroke-width="2"
            stroke-linecap="round"
            stroke-linejoin="round"
            aria-hidden="true"
          >
            <circle cx="12" cy="12" r="10" />
            <circle v-if="index === currentIndex" cx="12" cy="12" r="3.5" fill="currentColor" stroke="none" />
          </svg>

          <!-- Connector line: coloured when the next step is completed -->
          <div
            v-if="index < steps.length - 1"
            class="tracking-line"
            :class="{
              completed: steps[index + 1]?.isCompleted,
              pending: !steps[index + 1]?.isCompleted,
            }"
          />
        </div>

        <div class="tracking-content">
          <p class="tracking-step-name">
            {{ step.name }}
            <span class="sr-only">
              — {{ step.isCompleted ? 'concluído' : index === currentIndex ? 'em curso' : 'pendente' }}
            </span>
          </p>
          <p class="tracking-step-timestamp">{{ step.timestamp }}</p>
        </div>
      </li>
    </ol>

    <p v-else class="tracking-empty">
      {{ emptyText }}
    </p>
  </div>
</template>

<style scoped>
.order-tracking {
  width: 100%;
}
.tracking-steps {
  list-style: none;
  display: flex;
  flex-direction: column;
}
.tracking-step {
  display: flex;
}
.tracking-indicator {
  display: flex;
  flex-direction: column;
  align-items: center;
}
.tracking-icon {
  display: block;
  flex-shrink: 0;
  width: 20px;
  height: 20px;
}
.tracking-icon.completed {
  color: var(--c-ink);
}
.tracking-icon.pending {
  color: var(--c-border-strong);
}
.current .tracking-icon.pending {
  color: var(--c-ink);
}
.failed .tracking-icon.completed {
  color: var(--c-ruby);
}
.tracking-line {
  width: 1.5px;
  flex-grow: 1;
  min-height: 20px;
  margin: var(--s-1) 0;
}
.tracking-line.completed {
  background-color: var(--c-ink);
}
.tracking-line.pending {
  background-color: var(--c-border-strong);
}
.tracking-content {
  margin-left: var(--s-3);
  padding-bottom: var(--s-5);
}
.tracking-step:last-child .tracking-content {
  padding-bottom: 0;
}
.tracking-step-name {
  font-size: 14px;
  line-height: 20px;
  font-weight: 600;
  color: var(--c-ink);
}
.tracking-step:has(.tracking-icon.pending):not(.current) .tracking-step-name {
  color: var(--c-muted);
  font-weight: 500;
}
.failed .tracking-step-name {
  color: var(--c-ruby);
}
.tracking-step-timestamp {
  margin-top: 2px;
  font-size: 13px;
  line-height: 20px;
  color: var(--c-muted);
}
.tracking-empty {
  font-size: 13px;
  color: var(--c-muted);
  padding: var(--s-2) 0;
}
</style>
