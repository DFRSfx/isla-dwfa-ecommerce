<script setup lang="ts">
import type { OrderStatus } from '@/types'

withDefaults(
  defineProps<{
    status: OrderStatus
    labels?: Record<OrderStatus, string>
  }>(),
  {
    labels: () => ({
      pending: 'Pending',
      paid: 'Paid',
      shipped: 'Shipped',
      cancelled: 'Cancelled',
    }),
  },
)
</script>

<template>
  <span class="badge" :class="status">{{ labels[status] }}</span>
</template>

<style scoped>
.badge {
  display: inline-block;
  padding: var(--s-1) var(--s-2);
  border-radius: var(--r-sm);
  font-size: 10px;
  line-height: 14px;
  font-weight: 600;
  letter-spacing: 0.12em;
  text-transform: uppercase;
  white-space: nowrap;
}
.badge.pending {
  background-color: var(--c-amber-tint);
  color: var(--c-amber);
}
.badge.paid {
  background-color: var(--c-cobalt-tint);
  color: var(--c-cobalt);
}
.badge.shipped {
  background-color: var(--c-ink);
  color: var(--c-on-ink);
}
.badge.cancelled {
  background-color: var(--c-ruby-tint);
  color: var(--c-ruby);
}
</style>
