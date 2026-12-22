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
    product: Pick<Product, 'id' | 'name' | 'image_url' | 'image_webp_url' | 'image_thumb_url'>
    /** 'thumb' (400px) para a grelha, 'detail' (1200px) para a página do produto */
    variant?: 'thumb' | 'detail'
    /** Vista usada só pela figura procedural · view used only by the procedural figure */
    view?: GarmentView
  }>(),
  { variant: 'detail', view: 'front' },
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
      loading="lazy"
      decoding="async"
      @error="failed = true"
    />
  </picture>
  <GarmentFigure v-else :seed="props.product.id" :view="props.view" />
</template>

<style scoped>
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
  mix-blend-mode: multiply;
}
</style>
