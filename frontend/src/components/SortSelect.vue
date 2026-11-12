<script setup lang="ts">
import { useId } from 'vue'

export type SortOption = '' | 'price' | '-price'

defineProps<{ modelValue: SortOption }>()
const emit = defineEmits<{ 'update:modelValue': [value: SortOption] }>()

const OPTIONS: readonly { value: SortOption; label: string }[] = [
  { value: '', label: 'Mais recentes' },
  { value: 'price', label: 'Preço: menor para maior' },
  { value: '-price', label: 'Preço: maior para menor' },
]

const id = `sort-${useId()}`

function onChange(e: Event): void {
  const value = (e.target as HTMLSelectElement).value
  const match = OPTIONS.find((o) => o.value === value)
  emit('update:modelValue', match ? match.value : '')
}
</script>

<template>
  <div class="sort">
    <label :for="id" class="sr-only">Ordenar por</label>
    <select :id="id" class="sort__select" :value="modelValue" @change="onChange">
      <option v-for="o in OPTIONS" :key="o.value" :value="o.value">{{ o.label }}</option>
    </select>
    <svg class="sort__chevron" width="10" height="10" viewBox="0 0 10 10" aria-hidden="true">
      <path d="M1.5 3.5L5 7l3.5-3.5" fill="none" stroke="currentColor" stroke-width="1.5" />
    </svg>
  </div>
</template>

<style scoped>
.sort {
  position: relative;
}
.sort__select {
  appearance: none;
  height: 44px;
  padding: 0 var(--s-10) 0 var(--s-3);
  border: 1px solid var(--c-border-strong);
  border-radius: var(--r-md);
  background: var(--c-surface);
  color: var(--c-ink);
  font: inherit;
  font-size: 14px;
  cursor: pointer;
  transition: border-color var(--d-fast) var(--ease-std);
}
.sort__select:hover {
  border-color: var(--c-ink);
}
.sort__chevron {
  position: absolute;
  right: var(--s-3);
  top: 50%;
  transform: translateY(-50%);
  pointer-events: none;
  color: var(--c-ink);
}
</style>
