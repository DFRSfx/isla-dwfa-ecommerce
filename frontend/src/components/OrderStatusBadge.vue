<script setup lang="ts">
import type { OrderStatus } from '@/types'

defineProps<{ status: OrderStatus }>()
</script>

<template>
  <span class="badge" :class="status">
    <template v-if="status === 'pending'">Pending</template>
    <template v-else-if="status === 'paid'">Paid</template>
    <template v-else-if="status === 'shipped'">Shipped</template>
    <template v-else-if="status === 'cancelled'">Cancelled</template>
  </span>
</template>

<style scoped>
.badge {
  display: inline-block;
  padding: 0.25rem 0.5rem;
  font-size: 0.85rem;
  font-weight: 600;
  border-radius: 9999px;
  text-transform: capitalize;
}
.badge.pending {
  background-color: #fef3c7;
  color: #92400e;
}
.badge.paid {
  background-color: #dbeafe;
  color: #1e40af;
}
.badge.shipped {
  background-color: #d1fae5;
  color: #065f46;
}
.badge.cancelled {
  background-color: #fee2e2;
  color: #991b1b;
}
</style>
