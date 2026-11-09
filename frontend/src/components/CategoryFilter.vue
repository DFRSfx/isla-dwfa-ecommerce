<script setup lang="ts">
import { computed } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { get } from '@/api/client'
import { useFetch } from '@/composables/useFetch'
import type { Category, Paginated } from '@/types'

const route = useRoute()
const router = useRouter()

const { data, status } = useFetch<Paginated<Category>>(() =>
  get('/api/v1/categories/'),
)

const selectedCategory = computed({
  get: () => (route.query.category ? String(route.query.category) : ''),
  set: (val: string) => {
    router.replace({
      query: {
        ...route.query,
        category: val || undefined,
        page: undefined,
      },
    })
  },
})
</script>

<template>
  <div class="category-filter">
    <label for="category-select" class="visually-hidden">Filtrar por categoria</label>
    <select
      id="category-select"
      v-model="selectedCategory"
      class="category-select"
      :disabled="status === 'loading'"
      aria-label="Filtrar por categoria"
    >
      <option value="">Todas as categorias</option>
      <option
        v-for="cat in data?.results ?? []"
        :key="cat.id"
        :value="String(cat.id)"
      >
        {{ cat.name }}
      </option>
    </select>
  </div>
</template>

<style scoped>
.category-filter {
  display: inline-flex;
  align-items: center;
}

.category-select {
  padding: 0.6rem 1rem;
  border: 1px solid #cbd5e1;
  border-radius: 6px;
  background-color: #ffffff;
  color: #1e293b;
  font-size: 0.95rem;
  cursor: pointer;
  transition: border-color 0.2s ease;
}

.category-select:focus {
  outline: none;
  border-color: #2563eb;
  box-shadow: 0 0 0 2px rgba(37, 99, 235, 0.15);
}

.visually-hidden {
  position: absolute;
  width: 1px;
  height: 1px;
  margin: -1px;
  padding: 0;
  overflow: hidden;
  clip: rect(0, 0, 0, 0);
  border: 0;
}
</style>
