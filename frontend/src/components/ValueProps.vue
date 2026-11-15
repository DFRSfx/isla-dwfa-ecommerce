<script setup lang="ts">
import { vReveal } from '@/directives/motion'

interface ValueProp {
  title: string
  line: string
}

const PROPS: readonly ValueProp[] = [
  { title: 'Envio gratuito', line: 'Em compras superiores a 75€' },
  { title: 'Devoluções em 30 dias', line: 'Simples e gratuitas' },
  { title: 'Feito em Portugal', line: '100% algodão orgânico' },
  { title: 'Pagamento seguro', line: 'Stripe, Multibanco e MB Way' },
]
</script>

<template>
  <section class="vp" aria-label="Vantagens ISLA Studio">
    <ul class="vp__list">
      <li
        v-for="(p, i) in PROPS"
        :key="p.title"
        v-reveal="{ kind: 'up', delay: i * 0.07 }"
        class="vp__item"
      >
        <h3 class="vp__title">{{ p.title }}</h3>
        <p class="vp__line">{{ p.line }}</p>
      </li>
    </ul>
  </section>
</template>

<style scoped>
.vp__list {
  list-style: none;
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: var(--s-8) var(--s-5);
}
.vp__item {
  padding-top: var(--s-4);
  border-top: 1px solid var(--c-ink);
}
.vp__title {
  font-family: var(--font-display);
  font-size: var(--t-h3);
  line-height: 1.15;
  font-weight: 400;
  letter-spacing: -0.01em;
}
.vp__line {
  margin-top: var(--s-2);
  font-size: var(--t-small);
  color: var(--c-muted);
}
@media (max-width: 900px) {
  .vp__list {
    grid-template-columns: 1fr 1fr;
  }
}
@media (max-width: 420px) {
  .vp__list {
    grid-template-columns: 1fr;
    gap: var(--s-6);
  }
}
</style>
