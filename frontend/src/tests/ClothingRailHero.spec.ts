import { describe, it, expect, vi } from 'vitest'
import { mount } from '@vue/test-utils'
import type { Product } from '@/types'

vi.mock('vue-router', () => ({
  RouterLink: { props: ['to'], template: '<a class="router-link"><slot /></a>' },
}))

import ClothingRailHero from '@/components/ClothingRailHero.vue'

function product(id: number, overrides: Partial<Product> = {}): Product {
  return {
    id,
    name: `Peça ${id}`,
    sku: `ISL-${id}`,
    category: 1,
    category_name: 'T-Shirts',
    price: '30.00',
    stock: 20,
    is_active: true,
    created_at: '2026-11-01T10:00:00Z',
    updated_at: '2026-11-01T10:00:00Z',
    image_url: null,
    image_webp_url: null,
    image_thumb_url: null,
    ...overrides,
  }
}

const many = (n: number) => Array.from({ length: n }, (_, i) => product(i + 1))

describe('ClothingRailHero (capa com peças da API)', () => {
  it('pendura no máximo sete peças, todas vindas dos produtos recebidos', () => {
    const wrapper = mount(ClothingRailHero, { props: { products: many(12) } })
    const garments = wrapper.findAll('a.garment')
    expect(garments).toHaveLength(7)
    expect(garments[0]!.attributes('href')).toMatch(/products\/1$/)
    expect(garments[0]!.attributes('aria-label')).toMatch(/^Peça 1, 30,00/)
  })

  it('escapa o nome do produto na legenda', () => {
    const wrapper = mount(ClothingRailHero, {
      props: { products: [product(1, { name: '<b>Tee</b>' })] },
    })
    expect(wrapper.find('.caption__name').text()).toBe('<b>Tee</b>')
    expect(wrapper.find('.caption__name b').exists()).toBe(false)
  })

  it('sem produtos (lista vazia ou erro da API) fica só o título, sem varão', () => {
    const wrapper = mount(ClothingRailHero, { props: { products: [] } })
    expect(wrapper.find('h1').text()).toContain('Portugal')
    expect(wrapper.find('.rail').exists()).toBe(false)
    expect(wrapper.find('.caption').exists()).toBe(false)
  })

  it('enquanto carrega mostra o varão em skeleton, marcado como ocupado', () => {
    const wrapper = mount(ClothingRailHero, { props: { products: [], loading: true } })
    expect(wrapper.find('.rail').attributes('aria-busy')).toBe('true')
    expect(wrapper.findAll('.rail__slot--sk').length).toBeGreaterThan(0)
    expect(wrapper.find('a.garment').exists()).toBe(false)
  })

  it('o foco roda a peça para a frente e a legenda acompanha', async () => {
    const wrapper = mount(ClothingRailHero, { props: { products: many(4) } })
    const garments = wrapper.findAll('a.garment')
    await garments[3]!.trigger('focus')
    expect(wrapper.findAll('.rail__slot')[3]!.classes()).toContain('is-active')
    expect(wrapper.find('.caption__name').text()).toBe('Peça 4')
    expect(garments[3]!.attributes('aria-current')).toBe('true')
  })

  it('com rato ou teclado, clicar abre logo a peça (emite select com o produto)', async () => {
    const products = many(3)
    const wrapper = mount(ClothingRailHero, { props: { products } })
    await wrapper.findAll('a.garment')[1]!.trigger('click')
    expect(wrapper.emitted('select')).toEqual([[products[1]]])
  })

  it('em touch o primeiro toque só roda a peça; o segundo abre-a', async () => {
    const products = many(5)
    const wrapper = mount(ClothingRailHero, { props: { products } })
    const last = wrapper.findAll('a.garment')[4]!

    await last.trigger('pointerdown', { pointerType: 'touch' })
    await last.trigger('click')
    expect(wrapper.emitted('select')).toBeUndefined()
    expect(wrapper.findAll('.rail__slot')[4]!.classes()).toContain('is-active')

    await last.trigger('pointerdown', { pointerType: 'touch' })
    await last.trigger('click')
    expect(wrapper.emitted('select')).toEqual([[products[4]]])
  })

  it('Ctrl+clique deixa o browser abrir o href noutro separador (não emite select)', async () => {
    const wrapper = mount(ClothingRailHero, { props: { products: many(2) } })
    await wrapper.findAll('a.garment')[0]!.trigger('click', { ctrlKey: true })
    expect(wrapper.emitted('select')).toBeUndefined()
  })

  it('"Ver peça" abre a peça ativa', async () => {
    const products = many(3)
    const wrapper = mount(ClothingRailHero, { props: { products } })
    await wrapper.find('.hero__cta--piece').trigger('click')
    // Com três peças a ativa por omissão é a terceira (índice 2).
    expect(wrapper.emitted('select')).toEqual([[products[2]]])
  })
})
