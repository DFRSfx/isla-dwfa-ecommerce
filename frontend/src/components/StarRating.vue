<script setup lang="ts">
import { computed, ref, useId } from 'vue'

const props = withDefaults(
  defineProps<{
    modelValue: number
    readonly?: boolean
    size?: number
    label?: string
  }>(),
  { readonly: false, size: 16, label: 'Classificação' },
)

const emit = defineEmits<{
  'update:modelValue': [value: number]
}>()

const name = `stars-${useId()}`
const hover = ref(0)
const shown = computed(() => (hover.value > 0 ? hover.value : props.modelValue))

/** Width of the gold layer for fractional read-only averages (e.g. 4.3 → 86%). */
const fillPercent = computed(() => `${(Math.max(0, Math.min(5, props.modelValue)) / 5) * 100}%`)

const STAR = 'M8 1.2l1.95 4.2 4.6.5-3.43 3.1.96 4.53L8 11.2l-4.08 2.33.96-4.53L1.45 5.9l4.6-.5z'
</script>

<template>
  <span
    v-if="readonly"
    class="stars stars--readonly"
    role="img"
    :aria-label="`${modelValue.toFixed(1)} de 5 estrelas`"
    :style="{ '--star': `${size}px` }"
  >
    <span class="stars__row stars__row--empty">
      <svg v-for="n in 5" :key="n" :width="size" :height="size" viewBox="0 0 16 16" aria-hidden="true">
        <path :d="STAR" />
      </svg>
    </span>
    <span class="stars__row stars__row--filled" :style="{ width: fillPercent }">
      <svg v-for="n in 5" :key="n" :width="size" :height="size" viewBox="0 0 16 16" aria-hidden="true">
        <path :d="STAR" />
      </svg>
    </span>
  </span>

  <fieldset v-else class="stars stars--input" @mouseleave="hover = 0">
    <legend class="sr-only">{{ label }}</legend>
    <label
      v-for="n in 5"
      :key="n"
      class="stars__option"
      :class="{ 'is-on': n <= shown }"
      @mouseenter="hover = n"
    >
      <input
        type="radio"
        class="sr-only"
        :name="name"
        :value="n"
        :checked="modelValue === n"
        @change="emit('update:modelValue', n)"
      />
      <span class="sr-only">{{ n }} {{ n === 1 ? 'estrela' : 'estrelas' }}</span>
      <svg :width="size" :height="size" viewBox="0 0 16 16" aria-hidden="true">
        <path :d="STAR" />
      </svg>
    </label>
  </fieldset>
</template>

<style scoped>
.stars {
  display: inline-flex;
}
.stars--readonly {
  position: relative;
  line-height: 0;
}
.stars__row {
  display: inline-flex;
  gap: 2px;
}
.stars__row--empty {
  fill: var(--c-border);
}
.stars__row--filled {
  position: absolute;
  inset: 0 auto 0 0;
  overflow: hidden;
  fill: var(--c-accent);
  white-space: nowrap;
}
.stars__row svg {
  flex-shrink: 0;
}

.stars--input {
  border: none;
  gap: var(--s-1);
}
.stars__option {
  display: grid;
  place-items: center;
  width: 36px;
  height: 36px;
  border-radius: var(--r-md);
  fill: var(--c-border-strong);
  cursor: pointer;
  transition:
    fill var(--d-fast) var(--ease-std),
    transform var(--d-fast) var(--ease-std);
}
.stars__option.is-on {
  fill: var(--c-accent);
}
.stars__option:active {
  transform: scale(0.9);
}
.stars__option:has(input:focus-visible) {
  outline: 2px solid var(--c-focus);
  outline-offset: 0;
}
</style>
