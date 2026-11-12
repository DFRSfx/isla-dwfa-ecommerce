import { describe, it, expect, vi, beforeEach } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import LoginView from '@/views/LoginView.vue'
import * as authStore from '@/stores/auth'
import { ApiError } from '@/api/client'

const pushMock = vi.fn<(...args: unknown[]) => unknown>()
const routeQuery: { next?: string } = {}
vi.mock('vue-router', () => ({
  useRoute: () => ({ query: routeQuery }),
  useRouter: () => ({ push: pushMock }),
}))

async function submit(username = 'ana', password = 'pass1234') {
  const wrapper = mount(LoginView)
  await wrapper.find('#username').setValue(username)
  await wrapper.find('#password').setValue(password)
  await wrapper.find('form').trigger('submit.prevent')
  await flushPromises()
  return wrapper
}

describe('LoginView', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    pushMock.mockClear()
    vi.restoreAllMocks()
    delete routeQuery.next
  })

  it('um 401 mostra a mensagem de erro e não navega', async () => {
    const auth = authStore.useAuth()
    vi.spyOn(auth, 'login').mockRejectedValueOnce(
      new ApiError(401, { detail: 'No active account found with the given credentials' }),
    )

    const wrapper = await submit('wronguser', 'wrongpass')

    expect(wrapper.text()).toContain('credenciais inválidas')
    expect(pushMock).not.toHaveBeenCalled()
    expect((wrapper.find('#password').element as HTMLInputElement).value).toBe('')
  })

  it('um 429 mostra "demasiadas tentativas" e não navega', async () => {
    const auth = authStore.useAuth()
    vi.spyOn(auth, 'login').mockRejectedValueOnce(
      new ApiError(429, { detail: 'Request was throttled.' }),
    )

    const wrapper = await submit()

    expect(wrapper.text()).toContain('Demasiadas tentativas')
    expect(pushMock).not.toHaveBeenCalled()
  })

  it('depois do login sem ?next vai para /orders (route.query.next ?? "/orders")', async () => {
    const auth = authStore.useAuth()
    const login = vi.spyOn(auth, 'login').mockResolvedValueOnce()

    await submit()

    expect(login).toHaveBeenCalledWith('ana', 'pass1234')
    expect(pushMock).toHaveBeenCalledWith('/orders')
  })

  it('depois do login volta ao ?next de onde o guard o mandou', async () => {
    routeQuery.next = '/orders/new'
    const auth = authStore.useAuth()
    vi.spyOn(auth, 'login').mockResolvedValueOnce()

    await submit()

    expect(pushMock).toHaveBeenCalledWith('/orders/new')
  })

  it('ignora um ?next para outro site (open redirect)', async () => {
    routeQuery.next = '//evil.example/phish'
    const auth = authStore.useAuth()
    vi.spyOn(auth, 'login').mockResolvedValueOnce()

    await submit()

    expect(pushMock).toHaveBeenCalledWith('/orders')
  })
})
