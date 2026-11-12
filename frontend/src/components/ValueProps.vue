<script setup lang="ts">
interface ValueProp {
  icon: 'truck' | 'return' | 'leaf' | 'lock'
  title: string
  line: string
}

const PROPS: readonly ValueProp[] = [
  { icon: 'truck', title: 'Envio gratuito', line: 'Em compras superiores a 75€' },
  { icon: 'return', title: 'Devoluções em 30 dias', line: 'Simples e gratuitas' },
  { icon: 'leaf', title: 'Feito em Portugal', line: '100% algodão orgânico' },
  { icon: 'lock', title: 'Pagamento seguro', line: 'Stripe, Multibanco e MB Way' },
]
</script>

<template>
  <section class="vp" aria-label="Vantagens ISLA Studio">
    <ul class="vp__list">
      <li v-for="p in PROPS" :key="p.icon" class="vp__item">
        <svg
          class="vp__icon"
          width="20"
          height="20"
          viewBox="0 0 20 20"
          fill="none"
          stroke="currentColor"
          stroke-width="1.5"
          stroke-linejoin="round"
          aria-hidden="true"
        >
          <template v-if="p.icon === 'truck'">
            <path d="M1.5 5h10v8.5h-10zM11.5 8h4l3 3v2.5h-7" />
            <circle cx="5" cy="15" r="1.6" />
            <circle cx="14.5" cy="15" r="1.6" />
          </template>
          <template v-else-if="p.icon === 'return'">
            <path d="M4 8h9a4 4 0 0 1 0 8H8" />
            <path d="M7 5L4 8l3 3" />
          </template>
          <template v-else-if="p.icon === 'leaf'">
            <path d="M4 16C4 9 8.5 4 17 3.5 16.5 12 11.5 16 4 16z" />
            <path d="M4 16l7-7" />
          </template>
          <template v-else>
            <rect x="4" y="9" width="12" height="8.5" rx="1" />
            <path d="M6.5 9V6.5a3.5 3.5 0 0 1 7 0V9" />
          </template>
        </svg>
        <div>
          <h3 class="vp__title">{{ p.title }}</h3>
          <p class="vp__line">{{ p.line }}</p>
        </div>
      </li>
    </ul>
  </section>
</template>

<style scoped>
.vp {
  border-top: 1px solid var(--c-border);
  border-bottom: 1px solid var(--c-border);
}
.vp__list {
  list-style: none;
  display: grid;
  grid-template-columns: repeat(4, 1fr);
}
.vp__item {
  display: flex;
  align-items: flex-start;
  gap: var(--s-3);
  padding: var(--s-6) var(--s-6) var(--s-6) 0;
}
.vp__item + .vp__item {
  padding-left: var(--s-6);
  border-left: 1px solid var(--c-border);
}
.vp__icon {
  flex-shrink: 0;
  margin-top: 1px;
  color: var(--c-ink);
}
.vp__title {
  font-size: 14px;
  line-height: 20px;
  font-weight: 600;
}
.vp__line {
  font-size: 13px;
  line-height: 20px;
  color: var(--c-muted);
}

@media (max-width: 900px) {
  .vp__list {
    grid-template-columns: 1fr 1fr;
  }
  .vp__item,
  .vp__item + .vp__item {
    padding: var(--s-5) var(--s-4) var(--s-5) 0;
    border-left: none;
  }
  .vp__item:nth-child(even) {
    padding-left: var(--s-4);
    border-left: 1px solid var(--c-border);
  }
  .vp__item:nth-child(-n + 2) {
    border-bottom: 1px solid var(--c-border);
  }
}
</style>
