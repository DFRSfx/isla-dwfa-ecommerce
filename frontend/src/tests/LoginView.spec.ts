import { describe, it, expect, vi, beforeEach } from 'vitest'
import { mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import LoginView from '@/views/LoginView.vue'
import * as authStore from '@/stores/auth'

const pushMock = vi.fn<(...args: unknown[]) => unknown>()
vi.mock('vue-router', () => ({
  useRoute: () => ({ query: {} }),
  useRouter: () => ({ push: pushMock }),
}))

describe('LoginView', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    pushMock.mockClear()
    vi.restoreAllMocks()
  })

  it('um 401 mostra a mensagem de erro e não navega', async () => {
    const auth = authStore.useAuth()
    const { ApiError } = await import('@/api/client')
    const error401 = new ApiError(401, {
      detail: 'No active account found with the given credentials',
    })

    vi.spyOn(auth, 'login').mockRejectedValueOnce(error401)

    const wrapper = mount(LoginView)

    await wrapper.find('#username').setValue('wronguser')
    await wrapper.find('#password').setValue('wrongpass')
    await wrapper.find('form').trigger('submit.prevent')

    await vi.waitFor(() => {
      expect(wrapper.text()).toContain('credenciais inválidas')
    })

    expect(pushMock).not.toHaveBeenCalled()
  })
})
