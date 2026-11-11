<script setup lang="ts">
import { ref, onMounted, onUnmounted, computed } from 'vue'

export type GarmentKind = 'tee' | 'knit' | 'hoodie' | 'shirt' | 'jacket' | 'coat'

export interface RailGarment {
  id: string
  name: string
  description?: string
  kind?: GarmentKind
  color?: string
  trim?: string
  image?: string
  backImage?: string
  sideImage?: string
  tag?: string
  details?: string[]
}

export interface ClothingRailHeroLabels {
  front: string
  back: string
  close: string
  show: string
}

const props = withDefaults(
  defineProps<{
    items: RailGarment[]
    eyebrow?: string
    heading?: string
    caption?: string
    autoplay?: boolean
    interval?: number
    hanger?: 'wood' | 'matte' | 'none'
    labels?: ClothingRailHeroLabels
  }>(),
  {
    eyebrow: 'Interactive Wardrobe',
    heading: 'The Clothing Rail',
    caption: 'Hover or tap a piece on the rail to inspect',
    autoplay: false,
    interval: 2600,
    hanger: 'wood',
    labels: () => ({ front: 'Front', back: 'Back', close: 'Close', show: 'Show' })
  }
)

const emit = defineEmits<{
  (e: 'openChange', index: number | null): void
}>()

const VB_W = 200
const VB_H = 310
const ASPECT = VB_W / VB_H
const HOOK_TOP = 4
const RAIL_R = 4.6
const REST = -70
const PERSPECTIVE = 1100

const CREW = 'M80,34 C88,45 112,45 120,34'

interface GarmentArtFace {
  body: string
  sleeves?: string[]
  under?: string
  ribs?: string[]
  folds?: string[]
  hood?: string
  buttons?: Array<{ cx: number; cy: number; r: number }>
  drawstrings?: string[]
  cuffs?: string[]
}

interface GarmentArt {
  front: GarmentArtFace
  back: GarmentArtFace
}

const ART: Record<string, GarmentArt> = {
  tee: {
    front: {
      body: `${CREW} C132,36 146,40 156,45 C160,48 163,52 164,57 C158,72 152,88 152,102 L153,236 C128,241 72,241 47,236 L48,102 C48,88 42,72 36,57 C37,52 40,48 44,45 C54,40 68,36 80,34 Z`,
      sleeves: [
        'M44,45 C38,47 33,50 31,55 C24,64 17,76 13,92 C18,100 24,106 30,110 C35,106 42,102 48,102 C47,84 45,62 44,45 Z',
        'M156,45 C162,47 167,50 169,55 C176,64 183,76 187,92 C182,100 176,106 170,110 C165,106 158,102 152,102 C153,84 155,62 156,45 Z'
      ],
      under: 'M80,34 C90,30 110,30 120,34 C112,45 88,45 80,34 Z',
      ribs: ['M80,34 C88,45 112,45 120,34 L124,36 C114,50 86,50 76,36 Z'],
      folds: ['M40,56 C58,76 76,94 90,120', 'M160,56 C142,76 124,94 110,120', 'M70,126 C66,164 72,204 66,234']
    },
    back: {
      body: 'M80,34 C90,31 110,31 120,34 C132,36 146,40 156,45 C160,48 163,52 164,57 C158,72 152,88 152,102 L153,236 C128,241 72,241 47,236 L48,102 C48,88 42,72 36,57 C37,52 40,48 44,45 C54,40 68,36 80,34 Z',
      sleeves: [
        'M44,45 C38,47 33,50 31,55 C24,64 17,76 13,92 C18,100 24,106 30,110 C35,106 42,102 48,102 C47,84 45,62 44,45 Z',
        'M156,45 C162,47 167,50 169,55 C176,64 183,76 187,92 C182,100 176,106 170,110 C165,106 158,102 152,102 C153,84 155,62 156,45 Z'
      ],
      ribs: ['M80,34 C90,31 110,31 120,34 L121,38 C110,35 90,35 79,38 Z'],
      folds: ['M40,56 C60,74 80,88 96,104', 'M160,56 C140,74 120,88 104,104']
    }
  },
  knit: {
    front: {
      body: 'M80,34 C88,46 112,46 120,34 L158,46 C162,52 163,60 163,70 L163,226 C140,231 60,231 37,226 L37,70 C37,60 38,52 42,46 Z',
      sleeves: [
        'M42,46 C32,52 27,62 26,76 L20,216 C26,221 36,222 44,219 L47,98 C46,80 45,62 42,46 Z',
        'M158,46 C168,52 173,62 174,76 L180,216 C174,221 164,222 156,219 L153,98 C154,80 155,62 158,46 Z'
      ],
      under: 'M80,34 C90,30 110,30 120,34 C112,46 88,46 80,34 Z',
      ribs: [
        'M37,211 L163,211 L163,226 C140,231 60,231 37,226 Z',
        'M80,34 C88,46 112,46 120,34 L125,37 C115,53 85,53 75,37 Z'
      ],
      folds: ['M66,60 C62,110 70,160 64,210', 'M134,62 C138,112 130,162 136,210']
    },
    back: {
      body: 'M80,34 C90,31 110,31 120,34 L158,46 C162,52 163,60 163,70 L163,226 C140,231 60,231 37,226 L37,70 C37,60 38,52 42,46 Z',
      sleeves: [
        'M42,46 C32,52 27,62 26,76 L20,216 C26,221 36,222 44,219 L47,98 C46,80 45,62 42,46 Z',
        'M158,46 C168,52 173,62 174,76 L180,216 C174,221 164,222 156,219 L153,98 C154,80 155,62 158,46 Z'
      ],
      ribs: ['M37,211 L163,211 L163,226 C140,231 60,231 37,226 Z'],
      folds: ['M68,60 C64,110 70,160 66,210', 'M132,62 C136,112 130,162 134,210']
    }
  },
  hoodie: {
    front: {
      body: 'M80,36 C88,47 112,47 120,36 L160,48 C164,54 165,62 165,72 L165,228 C141,233 59,233 35,228 L35,72 C35,62 36,54 40,48 Z',
      sleeves: [
        'M40,48 C30,54 25,64 24,80 L18,218 C24,223 35,224 43,221 L46,100 C45,82 43,64 40,48 Z',
        'M160,48 C170,54 175,64 176,80 L182,218 C176,223 165,224 157,221 L154,100 C155,82 157,64 160,48 Z'
      ],
      hood: 'M72,42 C64,28 68,12 86,8 L114,8 C132,12 136,28 128,42 C116,30 84,30 72,42 Z',
      under: 'M78,38 C88,31 112,31 122,38 C112,48 88,48 78,38 Z',
      ribs: ['M35,213 L165,213 L165,228 C141,233 59,233 35,228 Z'],
      folds: ['M68,64 C64,110 70,140 66,148', 'M132,66 C136,110 130,140 134,148']
    },
    back: {
      body: 'M80,36 C90,32 110,32 120,36 L160,48 C164,54 165,62 165,72 L165,228 C141,233 59,233 35,228 L35,72 C35,62 36,54 40,48 Z',
      sleeves: [
        'M40,48 C30,54 25,64 24,80 L18,218 C24,223 35,224 43,221 L46,100 C45,82 43,64 40,48 Z',
        'M160,48 C170,54 175,64 176,80 L182,218 C176,223 165,224 157,221 L154,100 C155,82 157,64 160,48 Z'
      ],
      ribs: ['M35,213 L165,213 L165,228 C141,233 59,233 35,228 Z'],
      folds: ['M70,120 C66,160 72,190 68,212', 'M130,120 C134,160 128,190 132,212']
    }
  },
  shirt: {
    front: {
      body: 'M80,34 C88,40 112,40 120,34 L160,47 C164,53 165,60 165,70 L163,232 C150,244 124,242 100,238 C76,242 50,244 37,232 L35,70 C35,60 36,53 40,47 Z',
      sleeves: [
        'M40,47 C30,53 26,63 25,78 L21,204 L45,206 L47,98 C46,80 44,63 40,47 Z',
        'M160,47 C170,53 174,63 175,78 L179,204 L155,206 L153,98 C154,80 156,63 160,47 Z'
      ],
      under: 'M80,34 C90,29 110,29 120,34 L120,39 C110,34 90,34 80,39 Z',
      ribs: [],
      folds: ['M66,128 C62,170 68,200 62,234', 'M134,128 C138,170 132,200 138,234']
    },
    back: {
      body: 'M80,34 C90,30 110,30 120,34 L160,47 C164,53 165,60 165,70 L163,232 C150,244 124,242 100,238 C76,242 50,244 37,232 L35,70 C35,60 36,53 40,47 Z',
      sleeves: [
        'M40,47 C30,53 26,63 25,78 L21,204 L45,206 L47,98 C46,80 44,63 40,47 Z',
        'M160,47 C170,53 174,63 175,78 L179,204 L155,206 L153,98 C154,80 156,63 160,47 Z'
      ],
      ribs: [],
      folds: ['M70,90 C66,150 72,200 66,234', 'M130,90 C134,150 128,200 134,234']
    }
  },
  jacket: {
    front: {
      body: 'M80,34 C88,40 112,40 120,34 L162,48 C166,54 167,61 167,72 L166,230 L34,230 L33,72 C33,61 34,54 38,48 Z',
      sleeves: [
        'M38,48 C28,54 24,64 23,80 L19,218 C26,222 37,222 44,219 L46,100 C45,82 42,64 38,48 Z',
        'M162,48 C172,54 176,64 177,80 L181,218 C174,222 163,222 156,219 L154,100 C155,82 158,64 162,48 Z'
      ],
      under: 'M80,34 C90,30 110,30 120,34 L122,40 C110,35 90,35 78,40 Z',
      ribs: [],
      folds: ['M70,74 C66,110 72,130 68,150', 'M130,122 C134,136 130,146 132,150']
    },
    back: {
      body: 'M80,34 C90,30 110,30 120,34 L162,48 C166,54 167,61 167,72 L166,230 L34,230 L33,72 C33,61 34,54 38,48 Z',
      sleeves: [
        'M38,48 C28,54 24,64 23,80 L19,218 C26,222 37,222 44,219 L46,100 C45,82 42,64 38,48 Z',
        'M162,48 C172,54 176,64 177,80 L181,218 C174,222 163,222 156,219 L154,100 C155,82 158,64 162,48 Z'
      ],
      ribs: [],
      folds: ['M70,90 C66,150 72,196 68,228', 'M130,90 C134,150 128,196 132,228']
    }
  },
  coat: {
    front: {
      body: 'M80,34 C88,40 112,40 120,34 L164,50 C168,56 169,63 169,74 L174,294 L26,294 L31,74 C31,63 32,56 36,50 Z',
      sleeves: [
        'M36,50 C26,56 22,66 21,82 L16,240 C23,244 34,244 42,241 L45,104 C44,86 40,66 36,50 Z',
        'M164,50 C174,56 178,66 179,82 L184,240 C177,244 166,244 158,241 L155,104 C156,86 160,66 164,50 Z'
      ],
      under: 'M80,34 C90,28 110,28 120,34 L118,42 C110,37 90,37 82,42 Z',
      ribs: [],
      folds: ['M60,96 C56,170 64,230 54,292', 'M140,96 C144,170 136,230 146,292']
    },
    back: {
      body: 'M80,34 C90,30 110,30 120,34 L164,50 C168,56 169,63 169,74 L174,294 L26,294 L31,74 C31,63 32,56 36,50 Z',
      sleeves: [
        'M36,50 C26,56 22,66 21,82 L16,240 C23,244 34,244 42,241 L45,104 C44,86 40,66 36,50 Z',
        'M164,50 C174,56 178,66 179,82 L184,240 C177,244 166,244 158,241 L155,104 C156,86 160,66 164,50 Z'
      ],
      ribs: [],
      folds: ['M62,96 C58,170 66,230 56,292', 'M138,96 C142,170 134,230 144,292']
    }
  }
}

const SIDE_DATA: Record<GarmentKind, { hem: number; long: boolean; hood: boolean; width: number }> = {
  tee: { hem: 240, long: false, hood: false, width: 0.23 },
  knit: { hem: 232, long: true, hood: false, width: 0.25 },
  hoodie: { hem: 234, long: true, hood: true, width: 0.33 },
  shirt: { hem: 244, long: true, hood: false, width: 0.25 },
  jacket: { hem: 234, long: true, hood: false, width: 0.27 },
  coat: { hem: 296, long: true, hood: false, width: 0.27 }
}

const DEFAULT_SIDE = { hem: 240, long: false, hood: false, width: 0.23 }

function getSideShapes(kind: GarmentKind) {
  const s = SIDE_DATA[kind] ?? DEFAULT_SIDE
  const hem = s.hem
  const cuff = s.long ? hem - 24 : 104
  const body = `M86,60 C85,96 88,132 85,168 C83,196 84,${hem - 18} 85,${hem} C92,${hem + 5} 109,${hem + 5} 116,${hem} C117,${hem - 18} 118,196 116,168 C113,132 116,96 114,60 Z`
  const sleeve = `M84,56 C84,47 90,43 100,43 C110,43 116,47 116,56 C117,${Math.round(cuff * 0.62)} 119,${cuff - 14} 119,${cuff - 2} C119,${cuff + 4} 116,${cuff + 7} 111,${cuff + 7} C100,${cuff + 8} 90,${cuff + 6} 83,${cuff + 2} C80,${cuff - 1} 80,${cuff - 6} 81,${cuff - 10} C83,${cuff - 24} 83,70 84,56 Z`
  const hood = s.hood ? 'M110,46 C128,36 138,54 134,76 C130,90 118,94 113,86 C113,74 112,60 110,46 Z' : null
  return { body, sleeve, hood }
}

const HOOK_PATH = 'M100,36 L100,-0.4 C100,-3.4 102.2,-4.2 103.9,-2.8 C104.9,-2 105.4,-1.2 105.6,-0.2'
const BAR_PATH = 'M38,57 Q70,38 100,36 Q130,38 162,57'

// Component State
const stageRef = ref<HTMLDivElement | null>()
const stageWidth = ref(1000)
const activeIndex = ref<number | null>(null)
const openIndex = ref<number | null>(null)
const modalSide = ref<'front' | 'back'>('front')
const modalSpinAngle = ref(0)

const activeItem = computed(() => {
  if (activeIndex.value === null) return null
  return props.items[activeIndex.value] ?? null
})

const openItem = computed(() => {
  if (openIndex.value === null) return null
  return props.items[openIndex.value] ?? null
})

const height = computed(() => Math.min(360, Math.max(220, stageWidth.value * 0.35)))
const boxWidth = computed(() => height.value * ASPECT)
const railY = computed(() => Math.round(height.value * 0.07) + 10)
const railRadius = computed(() => Math.max(3, Math.round((RAIL_R / VB_H) * height.value * 10) / 10))

interface SimGarment {
  x: number
  vx: number
  tx: number
  turn: number
  vturn: number
  tturn: number
  swing: number
  vswing: number
}

const simState = ref<SimGarment[]>([])

function initSim() {
  simState.value = props.items.map(() => ({
    x: 0,
    vx: 0,
    tx: 0,
    turn: REST,
    vturn: 0,
    tturn: REST,
    swing: 0,
    vswing: 0
  }))
  layoutTargets()
}

function layoutTargets() {
  if (!stageRef.value) return
  stageWidth.value = stageRef.value.clientWidth
  const total = props.items.length
  if (total === 0) return
  const spacing = (stageWidth.value - 60) / total

  props.items.forEach((_, i) => {
    const s = simState.value[i]
    if (s) {
      s.tx = 30 + spacing * i + spacing / 2
      s.tturn = i === activeIndex.value ? 0 : REST
      if (s.x === 0) s.x = s.tx
    }
  })
}

let rafId = 0
let lastTime = 0

function loop(now: number) {
  const dt = Math.min(0.034, (now - (lastTime || now)) / 1000)
  lastTime = now

  simState.value.forEach((s) => {
    const ax = -130 * (s.x - s.tx) - 18 * s.vx
    s.vx += ax * dt
    s.x += s.vx * dt

    const at = -150 * (s.turn - s.tturn) - 19 * s.vturn
    s.vturn += at * dt
    s.turn += s.vturn * dt

    const as = -24 * s.swing - 2.1 * s.vswing
    s.vswing += as * dt
    s.swing += s.vswing * dt
  })

  rafId = requestAnimationFrame(loop)
}

function selectGarment(idx: number | null) {
  activeIndex.value = idx
  simState.value.forEach((s, i) => {
    s.tturn = i === idx ? 0 : REST
  })
  if (idx !== null && simState.value[idx]) {
    simState.value[idx].vswing += 12
  }
}

function openModal(idx: number) {
  openIndex.value = idx
  modalSide.value = 'front'
  modalSpinAngle.value = 0
  emit('openChange', idx)
}

function closeModal() {
  openIndex.value = null
  emit('openChange', null)
}

function setModalSide(side: 'front' | 'back') {
  modalSide.value = side
  modalSpinAngle.value = side === 'front' ? 0 : 180
}

onMounted(() => {
  initSim()
  rafId = requestAnimationFrame(loop)
  window.addEventListener('resize', layoutTargets)
})

onUnmounted(() => {
  cancelAnimationFrame(rafId)
  window.removeEventListener('resize', layoutTargets)
})
</script>

<template>
  <section class="clothing-rail-hero" @mouseleave="selectGarment(null)">
    <div class="rail-header">
      <p v-if="eyebrow" class="rail-eyebrow">{{ eyebrow }}</p>
      <h2 v-if="heading" class="rail-heading">{{ heading }}</h2>
    </div>

    <div
      ref="stageRef"
      class="rail-stage"
      :style="{ height: `${Math.round(railY + height + 24)}px` }"
    >
      <!-- Rail Bar -->
      <div
        class="rail-bar-wrap"
        :style="{ top: `${railY - railRadius}px`, height: `${railRadius * 2}px` }"
      >
        <div class="rail-bar"></div>
        <div class="rail-mount left"></div>
        <div class="rail-mount right"></div>
      </div>

      <!-- Garment Slots -->
      <div
        v-for="(item, i) in items"
        :key="item.id"
        class="garment-slot"
        :style="{
          width: `${boxWidth}px`,
          height: `${height}px`,
          top: `${railY - (HOOK_TOP / VB_H) * height}px`,
          transform: `translate3d(${(simState[i]?.x ?? 0) - boxWidth / 2}px, 0, 0)`,
          zIndex: i === activeIndex ? 30 : 10 + i
        }"
        @mouseenter="selectGarment(i)"
        @click="openModal(i)"
      >
        <div
          class="garment-swing"
          :style="{ transform: `rotate(${simState[i]?.swing ?? 0}deg)` }"
        >
          <!-- Side Profile View -->
          <div
            class="garment-side"
            :style="{
              transform: `perspective(${PERSPECTIVE}px) rotateY(${Math.min(1, Math.max(0, 1 - (simState[i]?.turn ?? REST) / REST) * 2) * -84}deg)`,
              opacity: (1 - (simState[i]?.turn ?? REST) / REST < 0.55 ? 1 : 0)
            }"
          >
            <svg
              :viewBox="`0 0 ${VB_W} ${VB_H}`"
              style="position: absolute; inset: 0; width: 100%; height: 100%; overflow: visible"
            >
              <path
                v-if="getSideShapes(item.kind ?? 'tee').hood"
                :d="getSideShapes(item.kind ?? 'tee').hood ?? ''"
                :fill="item.color ?? '#666'"
                stroke="black"
                stroke-opacity="0.2"
                stroke-width="1.2"
              />
              <path :d="getSideShapes(item.kind ?? 'tee').body" :fill="item.color ?? '#666'" />
              <path :d="getSideShapes(item.kind ?? 'tee').sleeve" :fill="item.color ?? '#666'" />
              <ellipse cx="100" cy="46" rx="10" ry="3.2" :fill="item.trim ?? '#444'" />
              <path :d="HOOK_PATH" fill="none" stroke="#d4d4d8" stroke-width="2.6" stroke-linecap="round" />
            </svg>
          </div>

          <!-- 3D Turning Front/Back Card -->
          <div
            class="garment-turn"
            :style="{
              transform: `perspective(${PERSPECTIVE}px) rotateY(${simState[i]?.turn ?? REST}deg)`,
              opacity: (1 - (simState[i]?.turn ?? REST) / REST > 0.45 ? 1 : 0)
            }"
          >
            <div class="garment-face front">
              <!-- Front Hanger -->
              <svg :viewBox="`0 0 ${VB_W} ${VB_H}`" class="hanger-svg">
                <path :d="BAR_PATH" fill="none" stroke="rgba(0,0,0,0.25)" stroke-width="9.5" stroke-linecap="round" transform="translate(0.6 1.6)" />
                <path :d="BAR_PATH" fill="none" stroke="#96522c" stroke-width="8.5" stroke-linecap="round" />
                <path :d="HOOK_PATH" fill="none" stroke="rgba(0,0,0,0.28)" stroke-width="3.4" stroke-linecap="round" transform="translate(0.9 1.1)" />
                <path :d="HOOK_PATH" fill="none" stroke="#d4d4d8" stroke-width="2.6" stroke-linecap="round" />
                <rect x="96" y="27" width="8" height="9" rx="2" fill="#d4d4d8" />
              </svg>
              <!-- Front Fabric -->
              <svg :viewBox="`0 0 ${VB_W} ${VB_H}`" class="fabric-svg">
                <path :d="ART[item.kind ?? 'tee']?.front.body" :fill="item.color ?? '#666'" />
                <path
                  v-for="(s, sIdx) in (ART[item.kind ?? 'tee']?.front.sleeves ?? [])"
                  :key="sIdx"
                  :d="s"
                  :fill="item.color ?? '#666'"
                />
                <path
                  v-for="(r, rIdx) in (ART[item.kind ?? 'tee']?.front.ribs ?? [])"
                  :key="`r-${rIdx}`"
                  :d="r"
                  :fill="item.trim ?? '#444'"
                />
              </svg>
            </div>

            <div class="garment-face back">
              <!-- Back Fabric -->
              <svg :viewBox="`0 0 ${VB_W} ${VB_H}`" class="fabric-svg">
                <path :d="ART[item.kind ?? 'tee']?.back.body" :fill="item.color ?? '#666'" />
                <path
                  v-for="(s, sIdx) in (ART[item.kind ?? 'tee']?.back.sleeves ?? [])"
                  :key="`b-${sIdx}`"
                  :d="s"
                  :fill="item.color ?? '#666'"
                />
              </svg>
            </div>
          </div>

          <!-- Tag -->
          <div
            v-if="item.tag"
            class="garment-tag"
            :style="{ top: `${(32 / VB_H) * height}px` }"
          >
            <span class="garment-tag-string"></span>
            <span class="garment-tag-card">{{ item.tag }}</span>
          </div>
        </div>
      </div>
    </div>

    <!-- Active Caption -->
    <div class="rail-caption-wrap">
      <p class="rail-caption-name">
        {{ activeItem ? activeItem.name : caption }}
      </p>
      <p v-if="activeItem?.description" class="rail-caption-desc">
        {{ activeItem.description }}
      </p>
    </div>

    <!-- Teleported Modal -->
    <Teleport to="body">
      <div v-if="openItem && openIndex !== null" class="rail-modal is-open">
        <div class="rail-modal-backdrop" @click="closeModal"></div>
        <button class="rail-modal-close" @click="closeModal">
          {{ labels.close }} ✕
        </button>
        <div class="rail-modal-content">
          <div class="rail-modal-figure">
            <div
              class="rail-modal-spin"
              :style="{ transform: `rotateY(${modalSpinAngle}deg)` }"
            >
              <div class="garment-face front">
                <svg :viewBox="`0 0 ${VB_W} ${VB_H}`" class="fabric-svg">
                  <path :d="ART[openItem.kind ?? 'tee']?.front.body" :fill="openItem.color ?? '#666'" />
                  <path
                    v-for="(s, sIdx) in (ART[openItem.kind ?? 'tee']?.front.sleeves ?? [])"
                    :key="sIdx"
                    :d="s"
                    :fill="openItem.color ?? '#666'"
                  />
                </svg>
              </div>
              <div class="garment-face back">
                <svg :viewBox="`0 0 ${VB_W} ${VB_H}`" class="fabric-svg">
                  <path :d="ART[openItem.kind ?? 'tee']?.back.body" :fill="openItem.color ?? '#666'" />
                </svg>
              </div>
            </div>
          </div>

          <div class="rail-modal-info">
            <span class="rail-modal-kicker">0{{ openIndex + 1 }} / 0{{ items.length }}</span>
            <h3 class="rail-modal-title">{{ openItem.name }}</h3>
            <p v-if="openItem.description" class="rail-modal-desc">
              {{ openItem.description }}
            </p>
            <ul v-if="openItem.details" class="rail-modal-details">
              <li v-for="d in openItem.details" :key="d">{{ d }}</li>
            </ul>
            <div class="rail-modal-sides">
              <button
                class="rail-modal-side-btn"
                :class="{ 'is-active': modalSide === 'front' }"
                @click="setModalSide('front')"
              >
                {{ labels.front }}
              </button>
              <button
                class="rail-modal-side-btn"
                :class="{ 'is-active': modalSide === 'back' }"
                @click="setModalSide('back')"
              >
                {{ labels.back }}
              </button>
            </div>
          </div>
        </div>
      </div>
    </Teleport>
  </section>
</template>

<style scoped>
.clothing-rail-hero {
  position: relative;
  width: 100%;
  user-select: none;
  isolation: isolate;
}
.rail-header {
  text-align: center;
  margin-bottom: 24px;
}
.rail-eyebrow {
  font-size: 11px;
  font-weight: 600;
  text-transform: uppercase;
  letter-spacing: 0.28em;
  color: #737373;
  margin-bottom: 8px;
}
.rail-heading {
  font-size: 32px;
  font-weight: 500;
  letter-spacing: -0.02em;
}
.rail-stage {
  position: relative;
  width: 100%;
  touch-action: pan-y;
  outline: none;
  overflow: visible;
}
.rail-bar-wrap {
  position: absolute;
  left: 0;
  right: 0;
  pointer-events: none;
  z-index: 0;
}
.rail-bar {
  position: absolute;
  inset: 0;
  border-radius: 999px;
  background: linear-gradient(to bottom, #dedede 0%, #ffffff 18%, #cccccc 38%, #888888 62%, #444444 100%);
  box-shadow: 0 1px 0 rgba(0, 0, 0, 0.18);
}
.rail-mount {
  position: absolute;
  top: 50%;
  transform: translateY(-50%);
  width: 16px;
  height: 28px;
  border-radius: 3px;
  background: linear-gradient(to right, #cfcfcf, #888888, #555555);
  box-shadow: 0 3px 6px rgba(0, 0, 0, 0.2);
}
.rail-mount.left { left: 6px; }
.rail-mount.right { right: 6px; }

.garment-slot {
  position: absolute;
  left: 0;
  border: none;
  background: none;
  cursor: pointer;
  outline: none;
  border-radius: 12px;
  transform-origin: 50% 1.29%;
}
.garment-slot:focus-visible {
  outline: 2px solid #000;
  outline-offset: 4px;
}
.garment-swing {
  position: absolute;
  inset: 0;
  transform-origin: 50% 1.29%;
}
.garment-turn {
  position: absolute;
  inset: 0;
  border-radius: 8px;
  transform-style: preserve-3d;
  transform-origin: 50% 50%;
}
.garment-face {
  position: absolute;
  inset: 0;
  backface-visibility: hidden;
}
.garment-face.back {
  transform: rotateY(180deg);
}
.garment-side {
  position: absolute;
  inset: 0;
  backface-visibility: hidden;
  transform-origin: 50% 50%;
}
.hanger-svg, .fabric-svg {
  position: absolute;
  inset: 0;
  width: 100%;
  height: 100%;
  overflow: visible;
}

.garment-tag {
  position: absolute;
  left: 50%;
  pointer-events: none;
  transform-origin: top center;
  transform: rotate(-12deg);
}
.garment-tag-string {
  display: block;
  width: 1px;
  height: 14px;
  background: rgba(0, 0, 0, 0.35);
  margin-left: 3px;
}
.garment-tag-card {
  display: block;
  white-space: nowrap;
  border-radius: 3px;
  border: 1px solid rgba(0, 0, 0, 0.1);
  background: #ffffff;
  padding: 4px 6px;
  font-size: 9px;
  font-weight: 700;
  color: #111;
  transform: translateX(-50%);
  box-shadow: 0 2px 6px rgba(0, 0, 0, 0.1);
}

.rail-caption-wrap {
  text-align: center;
  margin-top: 24px;
  min-height: 52px;
}
.rail-caption-name {
  font-size: 15px;
  font-weight: 600;
}
.rail-caption-desc {
  font-size: 13px;
  color: #666;
  max-width: 44ch;
  margin: 4px auto 0;
}

/* Modal */
.rail-modal {
  position: fixed;
  inset: 0;
  z-index: 100;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 24px;
  opacity: 0;
  pointer-events: none;
  transition: opacity 0.3s ease;
}
.rail-modal.is-open {
  opacity: 1;
  pointer-events: auto;
}
.rail-modal-backdrop {
  position: absolute;
  inset: 0;
  background: rgba(255, 255, 255, 0.88);
  backdrop-filter: blur(16px);
}
.rail-modal-close {
  position: absolute;
  top: 24px;
  right: 28px;
  z-index: 10;
  background: none;
  border: none;
  cursor: pointer;
  font-size: 13px;
  font-weight: 600;
  display: flex;
  align-items: center;
  gap: 6px;
  color: #666;
  padding: 8px 14px;
  border-radius: 999px;
}
.rail-modal-content {
  position: relative;
  display: grid;
  grid-template-columns: 1fr 340px;
  align-items: center;
  gap: 48px;
  max-width: 1000px;
  width: 100%;
  z-index: 1;
}
.rail-modal-figure {
  position: relative;
  aspect-ratio: 200 / 310;
  height: min(65vh, 560px);
  margin: 0 auto;
  cursor: grab;
  perspective: 1400px;
}
.rail-modal-spin {
  position: absolute;
  inset: 0;
  transform-style: preserve-3d;
  transform-origin: 50% 50%;
  transition: transform 0.6s cubic-bezier(0.16, 1, 0.3, 1);
}
.rail-modal-info {
  display: flex;
  flex-direction: column;
  gap: 12px;
}
.rail-modal-kicker {
  font-family: monospace;
  font-size: 11px;
  letter-spacing: 0.2em;
  color: #737373;
}
.rail-modal-title {
  font-size: 30px;
  font-weight: 500;
  letter-spacing: -0.02em;
}
.rail-modal-desc {
  font-size: 14px;
  color: #666;
  line-height: 1.6;
}
.rail-modal-details {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  list-style: none;
  margin-top: 8px;
  padding: 0;
}
.rail-modal-details li {
  border: 1px solid #e0e0e0;
  padding: 4px 10px;
  border-radius: 999px;
  font-size: 12px;
  color: #666;
}
.rail-modal-sides {
  display: flex;
  gap: 20px;
  margin-top: 12px;
}
.rail-modal-side-btn {
  background: none;
  border: none;
  cursor: pointer;
  font-size: 13px;
  font-weight: 600;
  color: #888;
  position: relative;
  padding-bottom: 4px;
}
.rail-modal-side-btn.is-active {
  color: #000;
}
.rail-modal-side-btn.is-active::after {
  content: '';
  position: absolute;
  bottom: 0;
  left: 0;
  right: 0;
  height: 2px;
  background: #000;
}
</style>
