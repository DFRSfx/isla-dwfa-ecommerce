<script setup lang="ts">
import { computed } from 'vue'
import type { Product } from '@/types'

const props = defineProps<{ product: Product }>()
const emit = defineEmits<{
  select: [id: number]
}>()

const stock = computed(() => props.product.stock ?? 0)
</script>

<template>
  <article class="product-card" @click="emit('select', props.product.id)">
    <h3>{{ props.product.name }}</h3>
    <p class="price">{{ props.product.price }} €</p>
    <p class="stock" :class="{ out: stock === 0 }">
      {{ stock > 0 ? `${stock} in stock` : 'Out of stock' }}
    </p>
  </article>
</template>

<style scoped>
.product-card {
  border: 1px solid #e2e8f0;
  border-radius: 8px;
  padding: 1rem;
  cursor: pointer;
  background: white;
  transition:
    transform 0.15s,
    box-shadow 0.15s;
}
.product-card:hover {
  transform: translateY(-2px);
  box-shadow: 0 4px 6px -1px rgba(0, 0, 0, 0.1);
}
.price {
  font-weight: 600;
  color: #2563eb;
  margin: 0.5rem 0;
}
.stock.out {
  color: #ef4444;
}
</style>
