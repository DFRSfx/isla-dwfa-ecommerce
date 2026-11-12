<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref } from 'vue'
import { hasFinePointer, prefersReducedMotion } from '@/utils/motion'
import { cursorLabelFor } from '@/utils/cursor'

/**
 * Cursor editorial: um disco com rótulo ("Ver", "Zoom") que acompanha o ponteiro por cima
 * de elementos com `data-cursor`. É um acrescento — o cursor nativo nunca é escondido, por
 * isso campos, botões e links continuam a mostrar o cursor de sempre.
 * Só existe em desktop com ponteiro fino e sem `prefers-reduced-motion`.
 */
const enabled = ref(false)
const label = ref('')
const visible = ref(false)
const disc = ref<HTMLElement | null>(null)

let frame = 0
let targetX = 0
let targetY = 0
let x = 0
let y = 0

function loop(): void {
  // Lerp curto: segue o ponteiro sem ficar para trás.
  x += (targetX - x) * 0.22
  y += (targetY - y) * 0.22
  if (disc.value) disc.value.style.transform = `translate3d(${x.toFixed(1)}px, ${y.toFixed(1)}px, 0)`
  frame = visible.value || Math.abs(targetX - x) > 0.5 || Math.abs(targetY - y) > 0.5
    ? requestAnimationFrame(loop)
    : 0
}

function onMove(e: PointerEvent): void {
  if (e.pointerType !== 'mouse') return
  targetX = e.clientX
  targetY = e.clientY
  const next = cursorLabelFor(e.target)
  if (next && !visible.value) {
    // Aparece já no sítio certo, em vez de atravessar o ecrã.
    x = targetX
    y = targetY
  }
  if (next) label.value = next
  visible.value = next !== null
  if (!frame && visible.value) frame = requestAnimationFrame(loop)
}

function hide(): void {
  visible.value = false
}

onMounted(() => {
  if (!hasFinePointer() || prefersReducedMotion()) return
  enabled.value = true
  document.addEventListener('pointermove', onMove, { passive: true })
  document.addEventListener('pointerdown', hide, { passive: true })
  document.documentElement.addEventListener('pointerleave', hide)
  window.addEventListener('blur', hide)
})

onBeforeUnmount(() => {
  cancelAnimationFrame(frame)
  document.removeEventListener('pointermove', onMove)
  document.removeEventListener('pointerdown', hide)
  document.documentElement.removeEventListener('pointerleave', hide)
  window.removeEventListener('blur', hide)
})
</script>

<template>
  <div v-if="enabled" ref="disc" class="cursor" :class="{ 'is-visible': visible }" aria-hidden="true">
    <span class="cursor__disc">{{ label }}</span>
  </div>
</template>

<style scoped>
.cursor {
  position: fixed;
  top: 0;
  left: 0;
  z-index: 90;
  pointer-events: none;
  will-change: transform;
}
.cursor__disc {
  position: absolute;
  top: 14px;
  left: 14px;
  display: grid;
  place-items: center;
  width: 64px;
  height: 64px;
  border-radius: var(--r-pill);
  background: var(--c-ink);
  color: var(--c-on-ink);
  font-size: 0.625rem;
  font-weight: 600;
  letter-spacing: 0.14em;
  text-transform: uppercase;
  transform: scale(0);
  opacity: 0;
  transition:
    transform var(--d-slow) var(--ease-out),
    opacity var(--d-base) var(--ease-std);
}
.cursor.is-visible .cursor__disc {
  transform: scale(1);
  opacity: 1;
}
</style>
