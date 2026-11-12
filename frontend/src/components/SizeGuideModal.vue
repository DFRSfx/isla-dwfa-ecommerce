<script setup lang="ts">
import { ref } from 'vue'
import BaseModal from '@/components/BaseModal.vue'
import { SIZES, type Size } from '@/utils/product'

withDefaults(defineProps<{ open: boolean; highlight?: Size | null }>(), { highlight: null })
const emit = defineEmits<{ close: [] }>()

type Unit = 'cm' | 'in'
type Range = readonly [number, number] | number

interface SizeRow {
  chest: Range
  waist: Range
  length: Range
}

/** Body measurements in centimetres; inches are derived. */
const CHART: Record<Size, SizeRow> = {
  XS: { chest: [86, 91], waist: [71, 76], length: 66 },
  S: { chest: [91, 97], waist: [76, 81], length: 69 },
  M: { chest: [97, 102], waist: [81, 86], length: 72 },
  L: { chest: [102, 109], waist: [86, 94], length: 74 },
  XL: { chest: [109, 117], waist: [94, 102], length: 76 },
}

const unit = ref<Unit>('cm')

function convert(cm: number): string {
  return unit.value === 'cm' ? String(cm) : (cm / 2.54).toFixed(1).replace('.', ',')
}

function show(value: Range): string {
  return typeof value === 'number' ? convert(value) : `${convert(value[0])}–${convert(value[1])}`
}
</script>

<template>
  <BaseModal :open="open" title="Guia de tamanhos" @close="emit('close')">
    <template #actions>
      <div class="units" role="group" aria-label="Unidade de medida">
        <button
          type="button"
          class="units__btn"
          :aria-pressed="unit === 'cm'"
          @click="unit = 'cm'"
        >
          CM
        </button>
        <button
          type="button"
          class="units__btn"
          :aria-pressed="unit === 'in'"
          @click="unit = 'in'"
        >
          IN
        </button>
      </div>
    </template>

    <table class="chart">
      <caption class="sr-only">
        Medidas do corpo por tamanho, em {{ unit === 'cm' ? 'centímetros' : 'polegadas' }}
      </caption>
      <thead>
        <tr>
          <th scope="col" class="kicker">Tamanho</th>
          <th scope="col" class="kicker">Peito</th>
          <th scope="col" class="kicker">Cintura</th>
          <th scope="col" class="kicker">Comprimento</th>
        </tr>
      </thead>
      <tbody>
        <tr v-for="size in SIZES" :key="size" :class="{ 'is-highlight': highlight === size }">
          <th scope="row">{{ size }}</th>
          <td class="num">{{ show(CHART[size].chest) }}</td>
          <td class="num">{{ show(CHART[size].waist) }}</td>
          <td class="num">{{ show(CHART[size].length) }}</td>
        </tr>
      </tbody>
    </table>

    <div class="howto">
      <h3 class="kicker">Como medir</h3>
      <dl>
        <div>
          <dt>Peito</dt>
          <dd>À volta da parte mais larga do peito, com a fita na horizontal, por baixo das axilas.</dd>
        </div>
        <div>
          <dt>Cintura</dt>
          <dd>À volta da cintura natural, acima do umbigo, sem apertar a fita.</dd>
        </div>
        <div>
          <dt>Comprimento</dt>
          <dd>Da costura do ombro junto à gola até à bainha, com a peça pousada na horizontal.</dd>
        </div>
      </dl>
      <p class="fit-note">
        O corte ISLA é oversized. Para um ajuste regular, escolhe um tamanho abaixo do habitual.
      </p>
    </div>
  </BaseModal>
</template>

<style scoped>
.units {
  display: inline-flex;
  border: 1px solid var(--c-border-strong);
  border-radius: var(--r-md);
  overflow: hidden;
}
.units__btn {
  height: 32px;
  padding: 0 var(--s-3);
  border: none;
  background: var(--c-surface);
  color: var(--c-muted);
  font: inherit;
  font-size: 11px;
  font-weight: 600;
  letter-spacing: 0.12em;
  cursor: pointer;
  transition:
    background-color var(--d-fast) var(--ease-std),
    color var(--d-fast) var(--ease-std);
}
.units__btn[aria-pressed='true'] {
  background: var(--c-ink);
  color: var(--c-on-ink);
}

.chart {
  width: 100%;
  border-collapse: collapse;
  font-size: 14px;
}
.chart th,
.chart td {
  padding: var(--s-3) var(--s-2);
  text-align: left;
  border-bottom: 1px solid var(--c-border);
}
.chart thead th {
  color: var(--c-muted);
  border-bottom-color: var(--c-ink);
}
.chart tbody th {
  font-weight: 600;
}
.chart td {
  color: var(--c-ink-2);
}
.chart tr.is-highlight th,
.chart tr.is-highlight td {
  background: var(--c-sunken);
  color: var(--c-ink);
}

.howto {
  margin-top: var(--s-8);
}
.howto .kicker {
  color: var(--c-muted);
  margin-bottom: var(--s-3);
}
.howto dl {
  display: grid;
  gap: var(--s-3);
}
.howto dt {
  font-size: 13px;
  font-weight: 600;
}
.howto dd {
  font-size: 13px;
  line-height: 20px;
  color: var(--c-muted);
}
.fit-note {
  margin-top: var(--s-5);
  padding-top: var(--s-4);
  border-top: 1px solid var(--c-border);
  font-size: 13px;
  line-height: 20px;
  color: var(--c-ink-2);
}
</style>
