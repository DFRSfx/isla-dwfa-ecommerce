import { describe, it, expect } from 'vitest'
import { mount } from '@vue/test-utils'
import ProductCard from '@/components/ProductCard.vue'
import type { Product } from '@/types'

describe('ProductCard', () => {
  const dummyProduct: Product = {
    id: 42,
    name: '<b>Lampada LED</b>',
    sku: 'SKU-001',
    category: 1,
    category_name: 'Iluminação',
    price: '19.99',
    stock: 5,
    is_active: true,
    created_at: '2026-11-09T10:00:00Z',
    updated_at: '2026-11-09T10:00:00Z',
  }

  it('escapa HTML no nome renderizando como texto', () => {
    const wrapper = mount(ProductCard, {
      props: { product: dummyProduct },
    })
    expect(wrapper.text()).toContain('<b>Lampada LED</b>')
    expect(wrapper.find('b').exists()).toBe(false)
  })

  it('emite select com o id ao clicar', async () => {
    const wrapper = mount(ProductCard, {
      props: { product: dummyProduct },
    })
    await wrapper.find('article').trigger('click')
    expect(wrapper.emitted('select')).toBeTruthy()
    expect(wrapper.emitted('select')![0]).toEqual([42])
  })
})
