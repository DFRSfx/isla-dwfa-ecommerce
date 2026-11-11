import { describe, it, expect, vi, beforeEach } from 'vitest'
import { mount } from '@vue/test-utils'
import CategoryFilter from '@/components/CategoryFilter.vue'
import * as client from '@/api/client'

const mockReplace = vi.fn<(...args: unknown[]) => unknown>()
const mockRoute = {
  query: {} as Record<string, string | undefined>,
}

vi.mock('vue-router', () => ({
  useRoute: () => mockRoute,
  useRouter: () => ({
    replace: mockReplace,
  }),
}))

describe('CategoryFilter.vue', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    mockRoute.query = {}
    vi.spyOn(client, 'get').mockResolvedValue({
      count: 2,
      next: null,
      previous: null,
      results: [
        { id: 1, name: 'Eletrónica', slug: 'eletronica' },
        { id: 2, name: 'Vestuário', slug: 'vestuario' },
      ],
    } as never)
  })

  it('renders category options and updates route query on change', async () => {
    const wrapper = mount(CategoryFilter)

    await new Promise((r) => setTimeout(r, 0))
    await wrapper.vm.$nextTick()

    const options = wrapper.findAll('option')
    expect(options.length).toBe(3)
    expect(options[0]?.text()).toBe('Todas as categorias')
    expect(options[1]?.text()).toBe('Eletrónica')
    expect(options[2]?.text()).toBe('Vestuário')

    await wrapper.find('select').setValue('1')
    expect(mockReplace).toHaveBeenCalledWith({
      query: {
        category: '1',
        page: undefined,
      },
    })
  })
})
