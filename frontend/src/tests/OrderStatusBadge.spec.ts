import { describe, it, expect } from 'vitest'
import { mount } from '@vue/test-utils'
import OrderStatusBadge from '@/components/OrderStatusBadge.vue'
import type { OrderStatus } from '@/types'

describe('OrderStatusBadge', () => {
  const cases: [OrderStatus, string][] = [
    ['pending', 'Pending'],
    ['paid', 'Paid'],
    ['shipped', 'Shipped'],
    ['cancelled', 'Cancelled'],
  ]

  cases.forEach(([status, expectedText]) => {
    it(`renderiza o texto certo para status "${status}"`, () => {
      const wrapper = mount(OrderStatusBadge, {
        props: { status },
      })
      expect(wrapper.text()).toBe(expectedText)
      expect(wrapper.classes()).toContain(status)
    })
  })
})
