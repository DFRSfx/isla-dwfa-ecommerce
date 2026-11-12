<script setup lang="ts">
import { RouterLink } from 'vue-router'
</script>

<template>
  <div class="state-block not-found">
    <p class="kicker not-found__code">Erro 404</p>
    <h3>Página não encontrada</h3>
    <p>O endereço pode estar errado ou a página foi removida.</p>
    <RouterLink :to="{ name: 'products' }" class="btn btn--secondary">Voltar à loja</RouterLink>
  </div>
</template>

<style scoped>
.not-found__code {
  color: var(--c-muted);
}
</style>
