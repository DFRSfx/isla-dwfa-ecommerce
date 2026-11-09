<script setup lang="ts">
import { computed } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { get } from '@/api/client'
import { useFetch } from '@/composables/useFetch'
import ProductCard from '@/components/ProductCard.vue'
import type { Paginated, Product } from '@/types'

const route = useRoute()
const router = useRouter()

const search = computed({
  get: () => String(route.query.search ?? ''),
  set: (v) =>
    router.replace({
      query: { ...route.query, search: v || undefined, page: undefined },
    }),
})

const page = computed(() => Number(route.query.page ?? 1))

const { data, status, error, reload } = useFetch<Paginated<Product>>(() =>
  get('/api/v1/products/', { search: search.value, page: page.value }),
)

function open(id: number) {
  router.push({ name: 'product', params: { id: String(id) } })
}

function goTo(p: number) {
  router.push({ query: { ...route.query, page: p > 1 ? p : undefined } })
}
</script>

<template>
  <div class="products-view">
    <header class="header">
      <h2>Catálogo de Produtos</h2>
      <input
        v-model.lazy="search"
        type="search"
        placeholder="Pesquisar por nome ou SKU..."
        class="search-input"
      />
    </header>

    <div v-if="status === 'loading'" class="loading">A carregar produtos...</div>
    <div v-else-if="status === 'error'" class="error">
      <p>{{ error }}</p>
      <button @click="reload">Tentar novamente</button>
    </div>
    <div v-else-if="data" class="content">
      <p class="count">{{ data.count }} produtos encontrados · Página {{ page }}</p>

      <div class="grid">
        <ProductCard
          v-for="p in data.results"
          :key="p.id"
          :product="p"
          @select="open"
        />
      </div>

      <nav class="pagination">
        <button :disabled="!data.previous" @click="goTo(page - 1)">‹ Anterior</button>
        <span class="page-indicator">Página {{ page }}</span>
        <button :disabled="!data.next" @click="goTo(page + 1)">Seguinte ›</button>
      </nav>
    </div>
  </div>
</template>

<style scoped>
.products-view {
  max-width: 1100px;
  margin: 0 auto;
  padding: 1.5rem;
}
.header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 1.5rem;
  gap: 1rem;
}
.search-input {
  padding: 0.6rem 1rem;
  border: 1px solid #cbd5e1;
  border-radius: 6px;
  width: 320px;
}
.count {
  color: #64748b;
  margin-bottom: 1rem;
}
.grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(240px, 1fr));
  gap: 1.25rem;
}
.pagination {
  margin-top: 2rem;
  display: flex;
  justify-content: center;
  align-items: center;
  gap: 1rem;
}
.pagination button {
  padding: 0.5rem 1rem;
  border: 1px solid #cbd5e1;
  background: white;
  border-radius: 6px;
  cursor: pointer;
}
.pagination button:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}
.loading,
.error {
  text-align: center;
  padding: 2rem;
}
.error {
  color: #ef4444;
}
</style>
