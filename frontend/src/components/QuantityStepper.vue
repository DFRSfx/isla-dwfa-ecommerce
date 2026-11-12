<script setup lang="ts">
const props = withDefaults(
  defineProps<{
    modelValue: number
    min?: number
    max: number
    size?: 'sm' | 'md'
    label: string
  }>(),
  { min: 1, size: 'md' },
)

const emit = defineEmits<{
  'update:modelValue': [value: number]
}>()

function set(value: number): void {
  const clamped = Math.min(Math.max(value, props.min), Math.max(props.max, props.min))
  if (clamped !== props.modelValue) emit('update:modelValue', clamped)
}
</script>

<template>
  <div class="stepper" :class="`stepper--${size}`" role="group" :aria-label="label">
    <button
      type="button"
      class="stepper__btn"
      :disabled="modelValue <= min"
      aria-label="Diminuir quantidade"
      @click="set(modelValue - 1)"
    >
      <svg width="12" height="12" viewBox="0 0 12 12" aria-hidden="true">
        <path d="M2 6h8" stroke="currentColor" stroke-width="1.5" />
      </svg>
    </button>
    <output class="stepper__value num" aria-live="polite">{{ modelValue }}</output>
    <button
      type="button"
      class="stepper__btn"
      :disabled="modelValue >= max"
      aria-label="Aumentar quantidade"
      @click="set(modelValue + 1)"
    >
      <svg width="12" height="12" viewBox="0 0 12 12" aria-hidden="true">
        <path d="M2 6h8M6 2v8" stroke="currentColor" stroke-width="1.5" />
      </svg>
    </button>
  </div>
</template>

<style scoped>
.stepper {
  display: inline-flex;
  align-items: stretch;
  border: 1px solid var(--c-border-strong);
  border-radius: var(--r-md);
  background: var(--c-surface);
}
.stepper--md {
  height: 52px;
}
.stepper--sm {
  height: 36px;
}
.stepper__btn {
  display: grid;
  place-items: center;
  width: 44px;
  border: none;
  background: transparent;
  color: var(--c-ink);
  cursor: pointer;
  transition: background-color var(--d-fast) var(--ease-std);
}
.stepper--sm .stepper__btn {
  width: 32px;
}
.stepper__btn:hover:not(:disabled) {
  background: var(--c-sunken);
}
.stepper__btn:disabled {
  color: var(--c-faint);
  cursor: not-allowed;
}
.stepper__value {
  display: grid;
  place-items: center;
  min-width: 36px;
  font-size: 15px;
  font-weight: 600;
}
.stepper--sm .stepper__value {
  min-width: 28px;
  font-size: 13px;
}
</style>
