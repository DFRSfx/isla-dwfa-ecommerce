import { describe, it, expect } from 'vitest'
import { mount } from '@vue/test-utils'
import ProductCard from '@/components/ProductCard.vue'
import { CARD_IMAGE_VARIANT } from '@/utils/product'
import { MORPH_NAME, morphProductId } from '@/utils/pageMorph'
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

  it('Ctrl+clique no nome deixa o browser abrir o href (não emite select)', async () => {
    const wrapper = mount(ProductCard, { props: { product: dummyProduct } })
    const link = wrapper.find('a.card__link')
    expect(link.attributes('href')).toMatch(/products\/42$/)
    await link.trigger('click', { ctrlKey: true })
    expect(wrapper.emitted('select')).toBeFalsy()
    await link.trigger('click')
    expect(wrapper.emitted('select')![0]).toEqual([42])
  })

  it('pede a miniatura por omissão e a imagem de 1200 px quando a grelha o destaca', () => {
    const withPhoto: Product = {
      ...dummyProduct,
      image_url: 'http://api.test/media/p.jpg',
      image_webp_url: 'http://api.test/media/webp/p.webp',
      image_thumb_url: 'http://api.test/media/thumbs/p.webp',
    }
    const normal = mount(ProductCard, { props: { product: withPhoto } })
    expect(normal.find('source').attributes('srcset')).toBe(withPhoto.image_thumb_url)

    const feature = mount(ProductCard, {
      props: { product: withPhoto },
      global: { provide: { [CARD_IMAGE_VARIANT as symbol]: 'detail' } },
    })
    expect(feature.find('source').attributes('srcset')).toBe(withPhoto.image_webp_url)
  })

  it('só o card do produto em transição leva o view-transition-name', async () => {
    const wrapper = mount(ProductCard, { props: { product: dummyProduct } })
    const media = (): HTMLElement => wrapper.find<HTMLElement>('.card__media').element
    expect(media().style.getPropertyValue('view-transition-name')).toBe('')

    morphProductId.value = 42
    await wrapper.vm.$nextTick()
    expect(media().getAttribute('style') ?? '').toContain(MORPH_NAME)

    morphProductId.value = 7
    await wrapper.vm.$nextTick()
    expect(media().getAttribute('style') ?? '').not.toContain(MORPH_NAME)
    morphProductId.value = null
  })

  it('adição rápida emite quickAdd com o tamanho e não emite select', async () => {
    const wrapper = mount(ProductCard, { props: { product: dummyProduct } })
    const sizeL = wrapper.findAll('.card__size').find((b) => b.text() === 'L')!
    await sizeL.trigger('click')
    expect(wrapper.emitted('quickAdd')![0]).toEqual([dummyProduct, 'L'])
    expect(wrapper.emitted('select')).toBeFalsy()
  })
})
