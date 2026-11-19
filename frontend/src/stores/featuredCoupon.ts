import { defineStore } from 'pinia'
import { ref } from 'vue'
import { api } from '@/api/client'
import type { FeaturedCoupon } from '@/types'

/**
 * Cupão em destaque na barra de anúncio da loja (público, GET /api/v1/coupons/featured/).
 * Só 1 cupão válido pode estar em destaque de cada vez; o gestor escolhe-o em /gestao/cupoes.
 */
export const useFeaturedCoupon = defineStore('featuredCoupon', () => {
  const coupon = ref<FeaturedCoupon | null>(null)

  async function load(): Promise<void> {
    try {
      const { data, response } = await api.GET('/api/v1/coupons/featured/')
      coupon.value = response.status === 200 && data ? data : null
    } catch {
      coupon.value = null
    }
  }

  function set(next: FeaturedCoupon | null): void {
    coupon.value = next
  }

  return { coupon, load, set }
})
