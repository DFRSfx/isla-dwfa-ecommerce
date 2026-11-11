<script setup lang="ts">
import { RouterLink } from 'vue-router'
import { get } from '@/api/client'
import { useFetch } from '@/composables/useFetch'
import type { Product } from '@/types'

const props = defineProps<{ id: string }>()

const {
  data: product,
  status,
  error,
  reload,
} = useFetch<Product>(() => get(`/api/v1/products/${props.id}/`))
</script>

<template>
  <div class="product-view">
    <RouterLink :to="{ name: 'products' }" class="back-link">
      ‹ Voltar aos produtos
    </RouterLink>

    <div v-if="status === 'loading'" class="loading">A carregar detalhes do produto...</div>
    <div v-else-if="status === 'error'" class="error">
      <p>Erro: {{ error }}</p>
      <button @click="reload">Tentar novamente</button>
    </div>
    <article v-else-if="product" class="details">
      <h1>{{ product.name }}</h1>
      <p class="sku">SKU: {{ product.sku }}</p>
      <p class="price">{{ product.price }} €</p>
      <p class="stock">Stock disponível: {{ product.stock }} unidades</p>
      <p v-if="product.description" class="description">{{ product.description }}</p>

      <div
        v-if="product.attributes && typeof product.attributes === 'object' && Object.keys(product.attributes).length"
        class="attributes"
      >
        <h3>Atributos do Artigo:</h3>
        <dl>
          <template v-for="(val, key) in (product.attributes as Record<string, unknown>)" :key="key">
            <dt>{{ key }}</dt>
            <dd>{{ val }}</dd>
          </template>
        </dl>
      </div>
    </article>
  </div>
</template>

<style scoped>
.product-view {
  max-width: 800px;
  margin: 0 auto;
  padding: 1.5rem;
}
.back-link {
  display: inline-block;
  margin-bottom: 1.5rem;
  color: #2563eb;
  text-decoration: none;
}
.details {
  background: white;
  border: 1px solid #e2e8f0;
  border-radius: 8px;
  padding: 2rem;
}
.price {
  font-size: 1.5rem;
  font-weight: 700;
  color: #2563eb;
  margin: 1rem 0;
}
.sku {
  color: #64748b;
  font-family: monospace;
}
.description {
  margin: 1.5rem 0;
  line-height: 1.6;
}
.attributes {
  margin-top: 2rem;
  border-top: 1px solid #e2e8f0;
  padding-top: 1rem;
}
dl {
  display: grid;
  grid-template-columns: 140px 1fr;
  gap: 0.5rem;
}
dt {
  font-weight: 600;
  color: #475569;
}
</style>
