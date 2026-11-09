<script setup lang="ts">
import { RouterLink } from 'vue-router'
</script>

<template>
  <div class="not-found">
    <h1>404</h1>
    <p>Página não encontrada.</p>
    <RouterLink :to="{ name: 'products' }">Voltar à loja</RouterLink>
  </div>
</template>

<style scoped>
.not-found {
  text-align: center;
  padding: 4rem 1.5rem;
}
h1 {
  font-size: 3rem;
  color: #ef4444;
}
a {
  color: #2563eb;
  text-decoration: underline;
}
</style>
