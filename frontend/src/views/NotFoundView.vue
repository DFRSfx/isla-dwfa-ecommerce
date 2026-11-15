<script setup lang="ts">
import { RouterLink } from 'vue-router'
</script>

<template>
  <div class="container not-found">
    <p class="not-found__code" aria-hidden="true">404</p>
    <div class="state-block not-found__body">
      <h3>Página não encontrada</h3>
      <p>O endereço pode estar errado ou a página foi removida.</p>
      <RouterLink :to="{ name: 'products' }" class="btn btn--secondary">Voltar à loja</RouterLink>
    </div>
  </div>
</template>

<style scoped>
.not-found {
  display: grid;
  grid-template-columns: minmax(0, 7fr) minmax(0, 5fr);
  align-items: end;
  column-gap: var(--s-10);
  padding-top: clamp(32px, 6vw, 96px);
}
/* O número é a ilustração: grande, em itálico, na cor de acento. */
.not-found__code {
  font-family: var(--font-display);
  font-size: clamp(7rem, 30vw, 26rem);
  font-style: italic;
  line-height: 0.8;
  letter-spacing: -0.04em;
  color: var(--c-accent);
}
.not-found__body {
  padding: 0 0 var(--s-6);
}
@media (max-width: 900px) {
  .not-found {
    grid-template-columns: minmax(0, 1fr);
    row-gap: var(--s-8);
  }
}
</style>
