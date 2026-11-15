<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import type { Product } from '@/types'
import GarmentFigure, { type GarmentView } from '@/components/GarmentFigure.vue'

/**
 * Fotografia do produto (WebP com fallback para o original) ou, sem foto / se falhar,
 * a figura procedural. · Product photo (WebP with the original as fallback) or, with no
 * photo / on load error, the procedural figure.
 */
const props = withDefaults(
  defineProps<{
    /**
     * As URLs são opcionais: uma linha do saco só guarda id e nome, e nesse caso (ou sem
     * fotografia) mostra-se a figura procedural.
     */
    product: Pick<Product, 'id' | 'name'> &
      Partial<Pick<Product, 'image_url' | 'image_webp_url' | 'image_thumb_url'>>
    /** 'thumb' (400px) para a grelha, 'detail' (1200px) para a página do produto */
    variant?: 'thumb' | 'detail'
    /** Vista usada só pela figura procedural · view used only by the procedural figure */
    view?: GarmentView
    /**
     * Imagem acima da dobra (a principal do detalhe): carrega já e com prioridade, para
     * não atrasar o LCP. Por omissão as imagens são `lazy`.
     */
    eager?: boolean
  }>(),
  { variant: 'detail', view: 'front', eager: false },
)

const failed = ref(false)

const webpSrc = computed(() =>
  props.variant === 'thumb'
    ? (props.product.image_thumb_url ?? props.product.image_webp_url)
    : props.product.image_webp_url,
)
const showPhoto = computed(() => Boolean(props.product.image_url) && !failed.value)

// Nova imagem (outro produto ou re-upload) merece nova tentativa · new image, new attempt
watch(
  () => props.product.image_url,
  () => {
    failed.value = false
  },
)
</script>

<template>
  <picture v-if="showPhoto" class="product-image">
    <source v-if="webpSrc" :srcset="webpSrc" type="image/webp" />
    <img
      class="product-image__img"
      :src="props.product.image_url ?? undefined"
      :alt="props.product.name"
      :loading="props.eager ? 'eager' : 'lazy'"
      :fetchpriority="props.eager ? 'high' : undefined"
      decoding="async"
      @error="failed = true"
    />
  </picture>
  <GarmentFigure v-else :seed="props.product.id" :view="props.view" />
</template>

<style scoped>
/* A moldura (card, galeria, linha do saco) define a proporção; a imagem preenche-a. */
.product-image {
  display: block;
  width: 100%;
  height: 100%;
}
.product-image__img {
  display: block;
  width: 100%;
  height: 100%;
  object-fit: contain;
}
</style>
