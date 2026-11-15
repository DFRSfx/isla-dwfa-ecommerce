<script setup lang="ts">
import { RouterLink } from 'vue-router'
import NewsletterForm from '@/components/NewsletterForm.vue'
import { useAuth } from '@/stores/auth'

const auth = useAuth()

const emit = defineEmits<{ 'open-size-guide': [] }>()

const year = new Date().getFullYear()
const PAYMENTS = ['Visa', 'Mastercard', 'Multibanco', 'MB Way'] as const
</script>

<template>
  <footer class="footer">
    <div class="container footer__mast" aria-hidden="true">
      <p class="footer__wordmark"><span>ISLA</span> <em>Studio</em></p>
    </div>

    <div class="container footer__grid">
      <nav class="footer__col" aria-labelledby="ft-shop">
        <h2 id="ft-shop" class="kicker footer__heading">Loja</h2>
        <ul>
          <li><RouterLink :to="{ name: 'products' }">Catálogo</RouterLink></li>
          <li>
            <RouterLink :to="{ name: 'products', query: { ordering: '-created_at' } }">
              Novidades
            </RouterLink>
          </li>
          <li v-if="auth.isLoggedIn">
            <RouterLink :to="{ name: 'orders' }">As minhas encomendas</RouterLink>
          </li>
          <li v-else><RouterLink :to="{ name: 'login' }">Entrar</RouterLink></li>
        </ul>
      </nav>

      <div class="footer__col">
        <h2 class="kicker footer__heading">Ajuda</h2>
        <ul>
          <li class="footer__text">Envios em 2–4 dias úteis</li>
          <li class="footer__text">Trocas e devoluções em 30 dias</li>
          <li>
            <button type="button" class="footer__link-btn" @click="emit('open-size-guide')">
              Guia de tamanhos
            </button>
          </li>
          <li class="footer__text">Apoio: seg–sex, 9h–18h</li>
        </ul>
      </div>

      <div class="footer__col">
        <h2 class="kicker footer__heading">ISLA Studio</h2>
        <p class="footer__about">
          Peças essenciais com corte oversized, desenhadas para durar. Confeção responsável em
          Portugal, em algodão 100% orgânico.
        </p>
      </div>

      <div class="footer__col footer__col--nl">
        <NewsletterForm />
      </div>
    </div>

    <div class="container footer__bottom">
      <p class="footer__copy">© {{ year }} ISLA Studio</p>
      <ul class="footer__payments" aria-label="Métodos de pagamento aceites">
        <li v-for="p in PAYMENTS" :key="p" class="micro">{{ p }}</li>
      </ul>
    </div>
  </footer>
</template>

<style scoped>
.footer {
  margin-top: var(--space-section);
  padding-top: var(--s-16);
  background: var(--c-night);
  color: var(--c-on-night);
}
.footer__mast {
  padding-bottom: var(--s-12);
  overflow: hidden;
}
.footer__wordmark {
  font-family: var(--font-display);
  font-size: clamp(3rem, 15.5vw, 17rem);
  line-height: 0.82;
  letter-spacing: -0.03em;
  white-space: nowrap;
}
.footer__wordmark span {
  font-weight: 500;
  letter-spacing: 0.02em;
}
.footer__wordmark em {
  color: var(--c-accent);
}
.footer__grid {
  display: grid;
  grid-template-columns: 1fr 1fr 1.2fr 1.4fr;
  gap: var(--s-10);
  padding-top: var(--s-12);
  padding-bottom: var(--s-16);
  border-top: 1px solid var(--c-on-night-rule);
}
.footer__heading {
  color: var(--c-on-night-muted);
  margin-bottom: var(--s-4);
  font-weight: 600;
}
.footer__col ul {
  list-style: none;
  display: grid;
  gap: var(--s-1);
}
.footer__col a,
.footer__link-btn {
  display: inline-flex;
  align-items: center;
  min-height: 32px;
  color: var(--c-on-night);
  font-size: var(--t-small);
}
.footer__col a:hover,
.footer__link-btn:hover {
  color: var(--c-on-night);
  text-decoration: underline;
}
.footer__link-btn {
  padding: 0;
  border: none;
  background: none;
  font: inherit;
  font-size: var(--t-small);
  cursor: pointer;
}
.footer__text {
  display: flex;
  align-items: center;
  min-height: 32px;
  font-size: var(--t-small);
  color: var(--c-on-night-muted);
}
.footer__about {
  font-size: var(--t-small);
  line-height: 1.6;
  color: var(--c-on-night-muted);
  max-width: 34ch;
}
.footer__bottom {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: var(--s-4);
  flex-wrap: wrap;
  padding-block: var(--s-6);
  border-top: 1px solid var(--c-on-night-rule);
}
.footer__copy {
  font-size: var(--t-caption);
  color: var(--c-on-night-muted);
}
.footer__payments {
  list-style: none;
  display: flex;
  flex-wrap: wrap;
  gap: var(--s-4);
}
.footer__payments li {
  color: var(--c-on-night-muted);
}
.footer :deep(:focus-visible) {
  outline-color: var(--c-on-night);
}
@media (max-width: 900px) {
  .footer__grid {
    grid-template-columns: 1fr 1fr;
  }
  .footer__col a,
  .footer__link-btn,
  .footer__text {
    min-height: 44px;
  }
}
@media (max-width: 640px) {
  .footer__grid {
    grid-template-columns: 1fr;
    gap: var(--s-8);
  }
}
</style>
