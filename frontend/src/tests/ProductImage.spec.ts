import { describe, it, expect } from 'vitest'
import { mount } from '@vue/test-utils'
import ProductImage from '@/components/ProductImage.vue'
import GarmentFigure from '@/components/GarmentFigure.vue'

const base = { id: 7, name: 'Camisola de lã' }
const withPhoto = {
  ...base,
  image_url: 'http://api.test/media/products/2026/11/camisola.jpg',
  image_webp_url: 'http://api.test/media/products/2026/11/webp/camisola.webp',
  image_thumb_url: 'http://api.test/media/products/2026/11/thumbs/camisola.webp',
}
const withoutPhoto = { ...base, image_url: null, image_webp_url: null, image_thumb_url: null }

describe('ProductImage', () => {
  it('renderiza <picture> com fonte WebP e <img> lazy quando há imagem', () => {
    const wrapper = mount(ProductImage, { props: { product: withPhoto } })

    const source = wrapper.find('picture source')
    expect(source.attributes('type')).toBe('image/webp')
    expect(source.attributes('srcset')).toBe(withPhoto.image_webp_url)
    const img = wrapper.find('picture img')
    expect(img.attributes('src')).toBe(withPhoto.image_url)
    expect(img.attributes('alt')).toBe('Camisola de lã')
    expect(img.attributes('loading')).toBe('lazy')
    expect(img.attributes('decoding')).toBe('async')
    expect(wrapper.findComponent(GarmentFigure).exists()).toBe(false)
  })

  it('a imagem acima da dobra (eager) carrega já e com prioridade', () => {
    const wrapper = mount(ProductImage, { props: { product: withPhoto, eager: true } })
    const img = wrapper.find('picture img')
    expect(img.attributes('loading')).toBe('eager')
    expect(img.attributes('fetchpriority')).toBe('high')
  })

  it('uma linha do saco (só id e nome, sem URLs) mostra a figura procedural', () => {
    const wrapper = mount(ProductImage, { props: { product: base, variant: 'thumb' } })
    expect(wrapper.find('picture').exists()).toBe(false)
    expect(wrapper.findComponent(GarmentFigure).props('seed')).toBe(7)
  })

  it('usa o thumbnail WebP na variante thumb', () => {
    const wrapper = mount(ProductImage, { props: { product: withPhoto, variant: 'thumb' } })

    expect(wrapper.find('source').attributes('srcset')).toBe(withPhoto.image_thumb_url)
  })

  it('mostra a figura procedural quando o produto não tem imagem', () => {
    const wrapper = mount(ProductImage, { props: { product: withoutPhoto } })

    expect(wrapper.find('picture').exists()).toBe(false)
    expect(wrapper.findComponent(GarmentFigure).props('seed')).toBe(7)
  })

  it('cai para a figura procedural quando a imagem falha a carregar', async () => {
    const wrapper = mount(ProductImage, { props: { product: withPhoto } })

    await wrapper.find('img').trigger('error')

    expect(wrapper.find('picture').exists()).toBe(false)
    expect(wrapper.findComponent(GarmentFigure).props('seed')).toBe(7)
  })

  it('volta a tentar quando a imagem muda depois de uma falha', async () => {
    const wrapper = mount(ProductImage, { props: { product: withPhoto } })
    await wrapper.find('img').trigger('error')

    await wrapper.setProps({ product: { ...withPhoto, image_url: `${withPhoto.image_url}?v=2` } })

    expect(wrapper.find('picture').exists()).toBe(true)
  })
})
