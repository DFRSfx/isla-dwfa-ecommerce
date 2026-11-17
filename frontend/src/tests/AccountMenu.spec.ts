import { describe, it, expect, vi, beforeEach } from 'vitest'
import { mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'

vi.mock('vue-router', () => ({
  useRouter: () => ({ push: vi.fn<(...args: unknown[]) => unknown>() }),
  useRoute: () => ({ fullPath: '/products', query: {} }),
  RouterLink: { props: ['to'], template: '<a :data-to="JSON.stringify(to)"><slot /></a>' },
}))

import AccountMenu from '@/components/AccountMenu.vue'
import { useAuth } from '@/stores/auth'

async function openMenuAs(groups: string[]) {
  const auth = useAuth()
  auth.user = { id: 1, username: 'u', groups }
  const wrapper = mount(AccountMenu, { global: { stubs: { transition: false } } })
  await wrapper.find('button[aria-haspopup="menu"]').trigger('click')
  return wrapper
}

describe('AccountMenu: a interface esconde o que é só de gestor', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
  })

  it('o gestor vê o link "Gestão de cupões" para /gestao/cupoes', async () => {
    const wrapper = await openMenuAs(['gestores'])
    const link = wrapper.findAll('[role="menuitem"]').find((a) => a.text().includes('Gestão de cupões'))
    expect(link).toBeDefined()
    expect(link!.attributes('data-to')).toContain('gestao-cupoes')
  })

  it('um cliente não vê o link (a API recusa-lhe na mesma com 403)', async () => {
    const wrapper = await openMenuAs([])
    expect(wrapper.text()).not.toContain('Gestão de cupões')
    expect(wrapper.text()).toContain('As minhas encomendas')
  })
})
