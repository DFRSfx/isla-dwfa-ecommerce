import { describe, it, expect, vi } from 'vitest'
import { flushPromises } from '@vue/test-utils'
import { nextTick, ref } from 'vue'
import { useFetch } from '@/composables/useFetch'
import { ApiError } from '@/api/client'

describe('useFetch (os três estados + reload)', () => {
  it('passa por loading e termina em ok com os dados', async () => {
    const { data, status } = useFetch(() => Promise.resolve({ count: 40 }))
    expect(status.value).toBe('loading')
    await flushPromises()
    expect(status.value).toBe('ok')
    expect(data.value).toEqual({ count: 40 })
  })

  it('um ApiError termina em error com a mensagem e o status HTTP (ex.: 404)', async () => {
    const { status, error, errorStatus } = useFetch(() =>
      Promise.reject(new ApiError(404, { status: 404, detail: 'No Product matches the given query.' })),
    )
    await flushPromises()
    expect(status.value).toBe('error')
    expect(error.value).toBe('No Product matches the given query.')
    expect(errorStatus.value).toBe(404)
  })

  it('re-executa quando uma dependência reativa muda (watchEffect) e reload repete o pedido', async () => {
    const page = ref(1)
    const load = vi.fn<(p: number) => Promise<number>>((p) => Promise.resolve(p))
    const { data, reload } = useFetch(() => load(page.value))
    await flushPromises()
    expect(data.value).toBe(1)

    page.value = 2
    await nextTick()
    await flushPromises()
    expect(data.value).toBe(2)

    await reload()
    expect(load).toHaveBeenCalledTimes(3)
  })

  it('uma resposta antiga e lenta nunca substitui uma mais recente', async () => {
    const search = ref('a')
    let resolveSlow!: (v: string) => void
    const { data } = useFetch(() =>
      search.value === 'a'
        ? new Promise<string>((r) => (resolveSlow = r))
        : Promise.resolve(`results for ${search.value}`),
    )
    search.value = 'ab'
    await nextTick()
    await flushPromises()
    resolveSlow('stale results for a')
    await flushPromises()
    expect(data.value).toBe('results for ab')
  })
})

describe('useFetch sem rede', () => {
  it('uma falha de rede (API parada) dá erro sem status HTTP e uma mensagem em português', async () => {
    const { status, error, errorStatus } = useFetch(() => Promise.reject(new TypeError('Failed to fetch')))
    await flushPromises()
    expect(status.value).toBe('error')
    expect(errorStatus.value).toBeNull()
    expect(error.value).toBe('Sem ligação ao servidor.')
  })
})
