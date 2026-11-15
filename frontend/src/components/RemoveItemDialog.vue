<script setup lang="ts">
import type { CartItem } from '@/stores/cart'
import { formatPrice, fromCents, toCents } from '@/utils/format'
import ConfirmDialog from '@/components/ConfirmDialog.vue'
import ProductImage from '@/components/ProductImage.vue'

/** Confirmation before removing a bag line; open while `item` is set. */
defineProps<{ item: CartItem | null }>()
const emit = defineEmits<{ confirm: []; cancel: [] }>()

function lineTotal(price: string, qty: number): string {
  return formatPrice(fromCents(toCents(price) * qty))
}
</script>

<template>
  <ConfirmDialog
    :open="item !== null"
    title="Remover artigo do saco"
    confirm-label="Remover artigo"
    tone="danger"
    @confirm="emit('confirm')"
    @cancel="emit('cancel')"
  >
    <p>Estás prestes a remover este artigo do teu saco:</p>
    <div v-if="item" class="remove-card">
      <div class="remove-card__thumb"><ProductImage :product="item.product" variant="thumb" /></div>
      <div>
        <p class="remove-card__name">{{ item.product.name }}</p>
        <p class="remove-card__meta">Tamanho {{ item.size }} · Qtd. {{ item.quantity }}</p>
        <p class="remove-card__price num">{{ lineTotal(item.product.price, item.quantity) }}</p>
      </div>
    </div>
    <p class="remove-note">Se mudares de ideias, podes voltar a adicioná-lo mais tarde.</p>
  </ConfirmDialog>
</template>

<style scoped>
.remove-card {
  display: flex;
  align-items: center;
  gap: var(--s-4);
  margin: var(--s-4) 0;
  padding: var(--s-4);
  background: var(--c-sunken);
  border-radius: var(--r-md);
}
.remove-card__thumb {
  flex-shrink: 0;
  display: grid;
  place-items: center;
  width: 64px;
  height: 80px;
  padding: var(--s-2);
  overflow: hidden;
  background: var(--c-media);
  border-radius: var(--r-sm);
}
.remove-card__name {
  color: var(--c-ink);
  font-size: 15px;
  font-weight: 600;
  line-height: 22px;
}
.remove-card__meta {
  font-size: 13px;
  color: var(--c-muted);
}
.remove-card__price {
  margin-top: var(--s-1);
  color: var(--c-ink);
  font-weight: 600;
}
.remove-note {
  font-size: 13px;
  color: var(--c-muted);
}
</style>
