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
        v-for="w in [56, 96, 80, 104, 72]"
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
        class="chip"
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
        class="chip"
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
/* Índice de revista: categorias em linha, a contagem como expoente. */
.chips {
  display: flex;
  gap: var(--s-5);
  overflow-x: auto;
  /* A última categoria desvanece quando a lista continua para lá da margem. */
  mask-image: linear-gradient(to right, #000 calc(100% - 28px), transparent);
  scroll-snap-type: x proximity;
  scrollbar-width: none;
  /* Let focus rings breathe inside the scroller. */
  padding: 4px;
  margin: -4px;
}
.chips::-webkit-scrollbar {
  display: none;
}
.chips__sk {
  flex-shrink: 0;
  height: 24px;
  margin: 10px 0;
}
.chip {
  position: relative;
  flex-shrink: 0;
  display: inline-flex;
  align-items: flex-start;
  gap: 3px;
  min-height: 44px;
  padding: 10px 0;
  border: none;
  background: none;
  color: var(--c-muted);
  font-family: var(--font-display);
  font-size: 1.25rem;
  line-height: 1.1;
  letter-spacing: -0.01em;
  scroll-snap-align: start;
  cursor: pointer;
  transition: color var(--d-base) var(--ease-std);
}
.chip::after {
  content: '';
  position: absolute;
  left: 0;
  right: 0;
  bottom: 6px;
  height: 1px;
  background: currentColor;
  transform: scaleX(0);
  transform-origin: left;
  transition: transform var(--d-slow) var(--ease-out);
}
.chip:hover {
  color: var(--c-ink);
}
.chip[aria-pressed='true'] {
  color: var(--c-ink);
  font-style: italic;
}
.chip[aria-pressed='true']::after {
  transform: scaleX(1);
}
.chip__count {
  font-family: var(--font-sans);
  font-size: var(--t-label);
  font-style: normal;
  font-weight: 500;
  line-height: 1.2;
  letter-spacing: 0;
  color: var(--c-muted);
}
</style>
