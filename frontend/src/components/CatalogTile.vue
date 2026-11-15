<script setup lang="ts">
import { provide } from 'vue'
import { CARD_IMAGE_VARIANT } from '@/utils/product'
import { vReveal } from '@/directives/motion'

/**
 * Célula da grelha do catálogo. Decide o tamanho (normal ou destaque editorial) e, com
 * isso, a resolução da fotografia que o `ProductCard` lá dentro vai pedir — o card
 * continua a receber só `product`.
 */
const props = withDefaults(
  defineProps<{
    /** Destaque: ocupa duas colunas e duas linhas e pede a imagem de 1200 px. */
    feature?: boolean
    /** Lado do destaque na grelha. */
    side?: 'start' | 'end'
    /** Atraso do reveal em segundos (escalona os cards da mesma linha). */
    delay?: number
  }>(),
  { feature: false, side: 'start', delay: 0 },
)

provide(CARD_IMAGE_VARIANT, props.feature ? 'detail' : 'thumb')
</script>

<template>
  <li
    v-reveal="{ kind: 'up', delay: props.delay }"
    class="tile"
    :class="{ 'tile--feature': props.feature, 'tile--end': props.feature && props.side === 'end' }"
  >
    <slot />
  </li>
</template>
