<script setup lang="ts">
import type { OrderTrackingStep } from '@/types'

withDefaults(
  defineProps<{
    steps?: OrderTrackingStep[]
    className?: string
    emptyText?: string
  }>(),
  {
    steps: () => [],
    className: '',
    emptyText: 'This order has no tracking information.',
  },
)
</script>

<template>
  <div class="order-tracking w-full max-w-md" :class="className">
    <div v-if="steps && steps.length > 0" class="tracking-steps">
      <div
        v-for="(step, index) in steps"
        :key="index"
        class="tracking-step flex"
        :data-testid="`step-${index}`"
      >
        <div class="tracking-indicator flex flex-col items-center">
          <!-- CheckCircle2 when completed -->
          <svg
            v-if="step.isCompleted"
            class="tracking-icon completed h-6 w-6 shrink-0 text-primary/70"
            viewBox="0 0 24 24"
            fill="none"
            stroke="currentColor"
            stroke-width="2"
            stroke-linecap="round"
            stroke-linejoin="round"
            aria-hidden="true"
          >
            <circle cx="12" cy="12" r="10" />
            <path d="m9 12 2 2 4-4" />
          </svg>

          <!-- Circle when not completed -->
          <svg
            v-else
            class="tracking-icon pending h-6 w-6 shrink-0 text-muted-foreground"
            viewBox="0 0 24 24"
            fill="none"
            stroke="currentColor"
            stroke-width="2"
            stroke-linecap="round"
            stroke-linejoin="round"
            aria-hidden="true"
          >
            <circle cx="12" cy="12" r="10" />
          </svg>

          <!-- Connector line -->
          <div
            v-if="index < steps.length - 1"
            class="tracking-line w-[1.5px] grow"
            :class="{
              'bg-primary/70 completed': steps[index + 1]?.isCompleted,
              'bg-muted-foreground pending': !steps[index + 1]?.isCompleted,
            }"
          />
        </div>

        <div class="tracking-content ml-3 pb-6">
          <p class="tracking-step-name text-sm font-medium">{{ step.name }}</p>
          <p class="tracking-step-timestamp text-sm text-muted-foreground">
            {{ step.timestamp }}
          </p>
        </div>
      </div>
    </div>

    <p v-else class="tracking-empty text-sm text-foreground/80">
      {{ emptyText }}
    </p>
  </div>
</template>

<style scoped>
.order-tracking {
  width: 100%;
  max-width: 28rem;
  margin-top: 1rem;
}

.tracking-steps {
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
  width: 1.5rem;
  height: 1.5rem;
  flex-shrink: 0;
  display: block;
}

.tracking-icon.completed {
  color: #059669; /* emerald-600 / primary 70% */
}

.tracking-icon.pending {
  color: #94a3b8; /* slate-400 / muted-foreground */
}

.tracking-line {
  width: 1.5px;
  flex-grow: 1;
  min-height: 1.5rem;
}

.tracking-line.completed {
  background-color: #059669;
}

.tracking-line.pending {
  background-color: #cbd5e1;
}

.tracking-content {
  margin-left: 0.75rem;
  padding-bottom: 1.5rem;
}

.tracking-step:last-child .tracking-content {
  padding-bottom: 0.25rem;
}

.tracking-step-name {
  font-size: 0.875rem;
  font-weight: 500;
  color: #0f172a;
  line-height: 1.25rem;
}

.tracking-step-timestamp {
  font-size: 0.875rem;
  color: #64748b;
  margin-top: 0.125rem;
  line-height: 1.25rem;
}

.tracking-empty {
  font-size: 0.875rem;
  color: #64748b;
  padding: 0.5rem 0;
}
</style>
