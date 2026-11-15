<script setup lang="ts">
import { ref, useId } from 'vue'

const props = withDefaults(defineProps<{ title: string; open?: boolean }>(), { open: false })

const isOpen = ref(props.open)
const panelId = `acc-${useId()}`
</script>

<template>
  <div class="acc" :class="{ 'is-open': isOpen }">
    <h4 class="acc__heading">
      <button
        type="button"
        class="acc__trigger"
        :aria-expanded="isOpen"
        :aria-controls="panelId"
        @click="isOpen = !isOpen"
      >
        <span>{{ title }}</span>
        <svg class="acc__icon" width="12" height="12" viewBox="0 0 12 12" aria-hidden="true">
          <path d="M1 6h10" stroke="currentColor" stroke-width="1.5" />
          <path class="acc__vertical" d="M6 1v10" stroke="currentColor" stroke-width="1.5" />
        </svg>
      </button>
    </h4>
    <div :id="panelId" class="acc__panel" role="region" :aria-hidden="!isOpen" :inert="!isOpen">
      <div class="acc__inner">
        <div class="acc__body">
          <slot />
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.acc {
  border-top: 1px solid var(--c-border);
}
.acc:last-child {
  border-bottom: 1px solid var(--c-border);
}
.acc__heading {
  font-size: var(--t-small);
  line-height: 22px;
}
.acc__trigger {
  display: flex;
  align-items: center;
  justify-content: space-between;
  width: 100%;
  min-height: 56px;
  padding: var(--s-4) 0;
  border: none;
  background: none;
  color: var(--c-ink);
  font: inherit;
  font-weight: 600;
  letter-spacing: 0.01em;
  text-align: left;
  cursor: pointer;
}
.acc__vertical {
  transform-origin: center;
  transition: transform var(--d-slow) var(--ease-out);
}
.is-open .acc__vertical {
  transform: scaleY(0);
}
.acc__panel {
  display: grid;
  grid-template-rows: 0fr;
  transition: grid-template-rows var(--d-base) var(--ease-std);
}
.is-open .acc__panel {
  grid-template-rows: 1fr;
}
.acc__inner {
  overflow: hidden;
}
.acc__body {
  padding-bottom: var(--s-5);
  font-size: var(--t-small);
  line-height: 1.6;
  color: var(--c-ink-2);
}
</style>
