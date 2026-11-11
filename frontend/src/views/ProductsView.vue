<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { get } from '@/api/client'
import { useFetch } from '@/composables/useFetch'
import { useDebounce } from '@/composables/useDebounce'
import ProductCard from '@/components/ProductCard.vue'
import CategoryFilter from '@/components/CategoryFilter.vue'
import ClothingRailHero from '@/components/ClothingRailHero.vue'
import type { Paginated, Product } from '@/types'
import type { RailGarment } from '@/types/clothingRail'

const featuredGarments: RailGarment[] = [
  {
    id: '1',
    name: 'ISLA Minimal Oversized Tee',
    kind: 'tee',
    color: '#0f172a',
    tag: '35 €',
    description: '100% algodão biológico 240 GSM com corte descontraído.',
    details: ['100% Algodão Orgânico', '240 GSM Heavyweight', 'Corte Loose Fit', 'Produzido em Portugal'],
  },
  {
    id: '2',
    name: 'Merino Knit Crewneck',
    kind: 'knit',
    color: '#334155',
    tag: '85 €',
    description: 'Malha fina de lã merino premium, respirável e confortável.',
    details: ['100% Lã Merino', 'Costuras reforçadas', 'Toque ultra-suave'],
  },
  {
    id: '3',
    name: 'Heavyweight Studio Hoodie',
    kind: 'hoodie',
    color: '#1e293b',
    tag: '65 €',
    description: 'Hoodie com capuz estruturado e bolso canguru embutido.',
    details: ['450 GSM French Terry', 'Capuz duplo estruturado', 'Sem cordões para corte minimal'],
  },
  {
    id: '4',
    name: 'Oxford Structured Shirt',
    kind: 'shirt',
    color: '#475569',
    tag: '55 €',
    description: 'Camisa clássica Oxford com colarinho abotoado e corte contemporâneo.',
    details: ['100% Algodão Oxford', 'Botões em madrepérola', 'Lavagem pré-encolhida'],
  },
  {
    id: '5',
    name: 'Technical Shell Jacket',
    kind: 'jacket',
    color: '#1e3a8a',
    tag: '120 €',
    description: 'Casaco técnico impermeável com acabamento repelente a água DWR.',
    details: ['Membrana 3 camadas 10k/10k', 'Fechos selados YKK Aquaguard', 'Punhos ajustáveis'],
  },
  {
    id: '6',
    name: 'Tailored Wool Coat',
    kind: 'coat',
    color: '#0f172a',
    tag: '160 €',
    description: 'Sobretudo estruturado em mistura de lã virgem e caxemira.',
    details: ['70% Lã Virgem, 30% Caxemira', 'Forro acetinado completo', 'Bolsos interiores embutidos'],
  },
]

const route = useRoute()
const router = useRouter()

const searchInput = ref(String(route.query.search ?? ''))
const debouncedSearch = useDebounce(searchInput, 300)

watch(debouncedSearch, (newVal) => {
  const current = String(route.query.search ?? '')
  if (newVal !== current) {
    router.replace({
      query: { ...route.query, search: newVal || undefined, page: undefined },
    })
  }
})

watch(
  () => route.query.search,
  (val) => {
    const s = String(val ?? '')
    if (s !== searchInput.value) {
      searchInput.value = s
    }
  },
)

const search = computed(() => String(route.query.search ?? ''))
const category = computed(() =>
  route.query.category ? Number(route.query.category) : undefined,
)
const page = computed(() => Number(route.query.page ?? 1))

const { data, status, error, reload } = useFetch<Paginated<Product>>(() =>
  get('/api/v1/products/', {
    search: search.value,
    page: page.value,
    category: category.value,
  }),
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
    <!-- Interactive 3D Clothing Rail Hero -->
    <section class="hero-section">
      <ClothingRailHero
        eyebrow="Coleção Outono / Inverno 2026"
        heading="Toque para rodar e inspecionar em 3D"
        caption="Passe o cursor por cima das peças para as rodar. Clique para ver em detalhe."
        :items="featuredGarments"
      />
    </section>

    <header class="header">
      <h2>Catálogo de Produtos</h2>
      <div class="filters">
        <CategoryFilter />
        <input
          v-model="searchInput"
          type="search"
          placeholder="Pesquisar por nome ou SKU..."
          class="search-input"
          aria-label="Pesquisar produtos"
        />
      </div>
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
.hero-section {
  margin-bottom: 2.5rem;
  border-radius: 12px;
  overflow: hidden;
  box-shadow: 0 4px 6px -1px rgba(0, 0, 0, 0.05), 0 2px 4px -1px rgba(0, 0, 0, 0.03);
}
.header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 1.5rem;
  gap: 1rem;
  flex-wrap: wrap;
}
.filters {
  display: flex;
  align-items: center;
  gap: 0.75rem;
  flex-wrap: wrap;
}
.search-input {
  padding: 0.6rem 1rem;
  border: 1px solid #cbd5e1;
  border-radius: 6px;
  width: 280px;
}
.search-input:focus {
  outline: none;
  border-color: #2563eb;
  box-shadow: 0 0 0 2px rgba(37, 99, 235, 0.15);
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
  display: flex;
  justify-content: center;
  align-items: center;
  gap: 1rem;
  margin-top: 2rem;
}
.pagination button {
  padding: 0.5rem 1rem;
  border: 1px solid #cbd5e1;
  border-radius: 6px;
  background-color: #ffffff;
  color: #1e293b;
  cursor: pointer;
}
.pagination button:disabled {
  opacity: 0.4;
  cursor: not-allowed;
}
.page-indicator {
  color: #475569;
  font-weight: 500;
}
.loading,
.error {
  text-align: center;
  padding: 3rem;
  color: #64748b;
}
.error {
  color: #ef4444;
}
.error button {
  margin-top: 1rem;
  padding: 0.5rem 1rem;
  background-color: #2563eb;
  color: white;
  border: none;
  border-radius: 6px;
  cursor: pointer;
}
</style>
