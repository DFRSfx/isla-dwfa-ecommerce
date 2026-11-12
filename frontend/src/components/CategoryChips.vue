<script setup lang="ts">
import { computed, onMounted } from 'vue'
import { useCategories } from '@/composables/useCategories'

defineProps<{ modelValue: number | null }>()
const emit = defineEmits<{ 'update:modelValue': [id: number | null] }>()

/* One shared request; counts come annotated by the API (product_count). */
const { categories, status, ensure } = useCategories()
const total = computed(() => categories.value.reduce((sum, c) => sum + c.product_count, 0))

onMounted(ensure)
</script>

<template>
  <div class="chips" role="group" aria-label="Filtrar por categoria" :aria-busy="status === 'loading'">
    <template v-if="status === 'loading'">
      <span
        v-for="w in [72, 104, 88, 112, 80]"
        :key="w"
        class="skeleton chips__sk"
        :style="{ width: `${w}px` }"
        aria-hidden="true"
      />
    </template>
    <!-- On error the filter is simply omitted; search and sort still work. -->
    <template v-else-if="status === 'ok'">
      <button
        type="button"
        class="chip kicker"
        :aria-pressed="modelValue === null"
        @click="emit('update:modelValue', null)"
      >
        Tudo
        <span class="chip__count num">{{ total }}</span>
      </button>
      <button
        v-for="c in categories"
        :key="c.id"
        type="button"
        class="chip kicker"
        :aria-pressed="modelValue === c.id"
        @click="emit('update:modelValue', c.id)"
      >
        {{ c.name }}
        <span class="chip__count num">{{ c.product_count }}</span>
      </button>
    </template>
  </div>
</template>

<style scoped>
.chips {
  display: flex;
  gap: var(--s-2);
  overflow-x: auto;
  scroll-snap-type: x proximity;
  scrollbar-width: none;
  /* Let focus rings breathe inside the scroller. */
  padding: 3px;
  margin: -3px;
}
.chips::-webkit-scrollbar {
  display: none;
}
.chips__sk {
  flex-shrink: 0;
  height: 36px;
  border-radius: var(--r-sm);
}
.chip {
  flex-shrink: 0;
  display: inline-flex;
  align-items: center;
  gap: var(--s-2);
  height: 36px;
  padding: 0 var(--s-3);
  border: 1px solid var(--c-border-strong);
  border-radius: var(--r-sm);
  background: var(--c-surface);
  color: var(--c-ink);
  font-family: inherit;
  scroll-snap-align: start;
  cursor: pointer;
  transition:
    background-color var(--d-base) var(--ease-std),
    border-color var(--d-base) var(--ease-std),
    color var(--d-base) var(--ease-std);
}
.chip:hover {
  border-color: var(--c-ink);
}
.chip[aria-pressed='true'] {
  background: var(--c-ink);
  border-color: var(--c-ink);
  color: var(--c-on-ink);
}
.chip__count {
  min-width: 2ch;
  color: var(--c-muted);
  font-weight: 500;
  letter-spacing: 0;
}
.chip[aria-pressed='true'] .chip__count {
  color: var(--c-on-ink-muted);
}
</style>
