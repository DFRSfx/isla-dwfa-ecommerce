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
    image_url: null,
    image_webp_url: null,
    image_thumb_url: null,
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

  it('mostra um único badge, com prioridade para stock baixo sobre novo', () => {
    const wrapper = mount(ProductCard, { props: { product: dummyProduct } })
    const badges = wrapper.findAll('.card__badge')
    expect(badges).toHaveLength(1)
    expect(badges[0]!.text()).toBe('Últimas unidades')
  })

  it('mostra Esgotado e esconde a adição rápida quando stock = 0', () => {
    const wrapper = mount(ProductCard, { props: { product: { ...dummyProduct, stock: 0 } } })
    expect(wrapper.find('.card__badge').text()).toBe('Esgotado')
    expect(wrapper.find('.card__quick').exists()).toBe(false)
  })

  it('adição rápida emite quickAdd com o tamanho e não emite select', async () => {
    const wrapper = mount(ProductCard, { props: { product: dummyProduct } })
    const sizeL = wrapper.findAll('.card__size').find((b) => b.text() === 'L')!
    await sizeL.trigger('click')
    expect(wrapper.emitted('quickAdd')![0]).toEqual([dummyProduct, 'L'])
    expect(wrapper.emitted('select')).toBeFalsy()
  })
})
