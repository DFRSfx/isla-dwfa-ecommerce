<script setup lang="ts">
import { computed, useId } from 'vue'
import { fabricTone } from '@/utils/product'

export type GarmentView = 'front' | 'back' | 'detail'

const props = withDefaults(
  defineProps<{
    seed: number
    view?: GarmentView
  }>(),
  { view: 'front' },
)

const uid = useId()
const shadeId = `shade-${uid}`
const ribId = `rib-${uid}`

const tone = computed(() => fabricTone(props.seed))
const fabric = computed(() => `var(--fabric-${tone.value})`)
/* Light fabrics (bone) get dark seams, everything else light seams. */
const seam = computed(() => (tone.value === 1 ? 'var(--fabric-seam-dark)' : 'var(--fabric-seam-light)'))
</script>

<template>
  <svg
    class="garment"
    viewBox="0 0 200 250"
    role="img"
    :aria-label="view === 'front' ? 'Vista frontal' : view === 'back' ? 'Vista traseira' : 'Detalhe do tecido'"
    preserveAspectRatio="xMidYMid meet"
  >
    <defs>
      <!-- Fabric shading: the only gradient allowed in the system. -->
      <linearGradient :id="shadeId" x1="0" y1="0" x2="1" y2="1">
        <stop offset="0%" stop-color="#ffffff" stop-opacity="0.10" />
        <stop offset="55%" stop-color="#000000" stop-opacity="0" />
        <stop offset="100%" stop-color="#000000" stop-opacity="0.22" />
      </linearGradient>
      <pattern :id="ribId" width="6" height="6" patternUnits="userSpaceOnUse">
        <rect width="6" height="6" :style="{ fill: fabric }" />
        <path d="M0 0 L0 6" :style="{ stroke: seam }" stroke-width="2.2" />
        <path d="M3 0 L3 6" stroke="#000000" stroke-opacity="0.12" stroke-width="0.8" />
      </pattern>
    </defs>

    <g v-if="view === 'detail'">
      <rect x="0" y="0" width="200" height="250" :fill="`url(#${ribId})`" />
      <rect x="0" y="0" width="200" height="250" :fill="`url(#${shadeId})`" />
      <!-- Stitched hem detail -->
      <path
        d="M0 200 H200"
        :style="{ stroke: seam }"
        stroke-width="1.4"
        stroke-dasharray="5 4"
      />
      <path d="M0 212 H200" :style="{ stroke: seam }" stroke-width="1.4" stroke-dasharray="5 4" />
    </g>

    <g v-else transform="translate(0 6)">
      <g :style="{ fill: fabric }">
        <path
          v-if="view === 'front'"
          d="M80,34 C88,45 112,45 120,34 C132,36 146,40 156,45 C160,48 163,52 164,57 C158,72 152,88 152,102 L153,236 C128,241 72,241 47,236 L48,102 C48,88 42,72 36,57 C37,52 40,48 44,45 C54,40 68,36 80,34 Z"
        />
        <path
          v-else
          d="M80,34 C90,30 110,30 120,34 C132,36 146,40 156,45 C160,48 163,52 164,57 C158,72 152,88 152,102 L153,236 C128,241 72,241 47,236 L48,102 C48,88 42,72 36,57 C37,52 40,48 44,45 C54,40 68,36 80,34 Z"
        />
        <path
          d="M44,45 C38,47 33,50 31,55 C24,64 17,76 13,92 C18,100 24,106 30,110 C35,106 42,102 48,102 C47,84 45,62 44,45 Z"
        />
        <path
          d="M156,45 C162,47 167,50 169,55 C176,64 183,76 187,92 C182,100 176,106 170,110 C165,106 158,102 152,102 C153,84 155,62 156,45 Z"
        />
      </g>
      <g :fill="`url(#${shadeId})`">
        <path
          d="M80,34 C88,45 112,45 120,34 C132,36 146,40 156,45 C160,48 163,52 164,57 C158,72 152,88 152,102 L153,236 C128,241 72,241 47,236 L48,102 C48,88 42,72 36,57 C37,52 40,48 44,45 C54,40 68,36 80,34 Z"
        />
      </g>
      <!-- Seams -->
      <g fill="none" :style="{ stroke: seam }" stroke-width="1.1">
        <path d="M48,102 C47,84 45,62 44,45" />
        <path d="M152,102 C153,84 155,62 156,45" />
        <path d="M49,228 C72,233 128,233 151,228" stroke-dasharray="3 3" />
      </g>
      <path
        v-if="view === 'front'"
        d="M80,34 C88,45 112,45 120,34 L124,36 C114,50 86,50 76,36 Z"
        :style="{ fill: seam }"
      />
      <path v-else d="M80,34 C90,30 110,30 120,34 L122,37 C110,33 90,33 78,37 Z" :style="{ fill: seam }" />
      <!-- Woven label on the back neck -->
      <rect v-if="view === 'back'" x="93" y="38" width="14" height="7" rx="1" :style="{ fill: seam }" />
    </g>
  </svg>
</template>

<style scoped>
.garment {
  width: 100%;
  height: auto;
  overflow: visible;
}
</style>
