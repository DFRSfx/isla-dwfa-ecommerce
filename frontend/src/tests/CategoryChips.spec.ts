import { describe, it, expect, vi, beforeEach } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import CategoryChips from '@/components/CategoryChips.vue'
import { resetCategoriesCache, useCategories } from '@/composables/useCategories'
import * as client from '@/api/client'

const CATEGORIES = {
  count: 2,
  next: null,
  previous: null,
  results: [
    { id: 1, name: 'T-Shirts', slug: 't-shirts', product_count: 7 },
    { id: 2, name: 'Hoodies', slug: 'hoodies', product_count: 5 },
  ],
}

function mockApi() {
  return vi.spyOn(client, 'get').mockResolvedValue(CATEGORIES as never)
}

describe('CategoryChips', () => {
  beforeEach(() => {
    vi.restoreAllMocks()
    resetCategoriesCache()
  })

  it('mostra skeletons enquanto carrega as categorias', () => {
    vi.spyOn(client, 'get').mockReturnValue(new Promise(() => {}))
    const wrapper = mount(CategoryChips, { props: { modelValue: null } })
    expect(wrapper.findAll('.chips__sk').length).toBeGreaterThan(0)
    expect(wrapper.find('[role="group"]').attributes('aria-busy')).toBe('true')
  })

  it('renderiza "Tudo" e uma chip por categoria, com a contagem vinda da API', async () => {
    mockApi()
    const wrapper = mount(CategoryChips, { props: { modelValue: null } })
    await flushPromises()

    const chips = wrapper.findAll('button.chip')
    expect(chips.map((c) => c.text().replace(/\s+/g, ' '))).toEqual([
      'Tudo 12',
      'T-Shirts 7',
      'Hoodies 5',
    ])
  })

  it('faz um único pedido à API (sem um pedido de contagem por categoria)', async () => {
    const spy = mockApi()
    mount(CategoryChips, { props: { modelValue: null } })
    await flushPromises()
    expect(spy).toHaveBeenCalledTimes(1)
    expect(spy).toHaveBeenCalledWith('/api/v1/categories/')
  })

  it('marca como pressionada a categoria selecionada', async () => {
    mockApi()
    const wrapper = mount(CategoryChips, { props: { modelValue: 2 } })
    await flushPromises()

    const pressed = wrapper.findAll('button.chip').filter((c) => c.attributes('aria-pressed') === 'true')
    expect(pressed).toHaveLength(1)
    expect(pressed[0]!.text()).toContain('Hoodies')
  })

  it('emite o id ao escolher uma categoria e null ao escolher "Tudo"', async () => {
    mockApi()
    const wrapper = mount(CategoryChips, { props: { modelValue: 1 } })
    await flushPromises()

    const chips = wrapper.findAll('button.chip')
    await chips[2]!.trigger('click')
    await chips[0]!.trigger('click')

    expect(wrapper.emitted('update:modelValue')).toEqual([[2], [null]])
  })

  it('não renderiza chips quando a API de categorias falha', async () => {
    vi.spyOn(client, 'get').mockRejectedValue(new Error('offline'))
    const wrapper = mount(CategoryChips, { props: { modelValue: null } })
    await flushPromises()

    expect(wrapper.findAll('button.chip')).toHaveLength(0)
    expect(wrapper.findAll('.chips__sk')).toHaveLength(0)
  })
})

describe('useCategories', () => {
  beforeEach(() => {
    vi.restoreAllMocks()
    resetCategoriesCache()
  })

  it('vários componentes partilham o mesmo pedido', async () => {
    const spy = mockApi()
    const a = useCategories()
    const b = useCategories()
    await Promise.all([a.ensure(), b.ensure()])
    expect(spy).toHaveBeenCalledTimes(1)
    expect(b.categories.value).toHaveLength(2)
  })

  it('depois de uma falha volta a tentar no próximo pedido', async () => {
    const spy = vi
      .spyOn(client, 'get')
      .mockRejectedValueOnce(new Error('429'))
      .mockResolvedValueOnce(CATEGORIES as never)
    const first = useCategories()
    await first.ensure()
    expect(first.status.value).toBe('error')

    const second = useCategories()
    await second.ensure()
    expect(second.status.value).toBe('ok')
    expect(spy).toHaveBeenCalledTimes(2)
  })
})
