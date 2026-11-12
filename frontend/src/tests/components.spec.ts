import { describe, it, expect } from 'vitest'
import { mount, flushPromises } from '@vue/test-utils'
import QuantityStepper from '@/components/QuantityStepper.vue'
import SizeGuideModal from '@/components/SizeGuideModal.vue'
import StarRating from '@/components/StarRating.vue'
import OrderStatusBadge from '@/components/OrderStatusBadge.vue'
import OrderTracking from '@/components/OrderTracking.vue'

describe('QuantityStepper', () => {
  it('emite o novo valor e respeita mínimo e máximo', async () => {
    const wrapper = mount(QuantityStepper, { props: { modelValue: 1, max: 2, label: 'Qtd' } })
    const [minus, plus] = wrapper.findAll('button')

    expect(minus!.attributes('disabled')).toBeDefined()
    await plus!.trigger('click')
    expect(wrapper.emitted('update:modelValue')).toEqual([[2]])

    await wrapper.setProps({ modelValue: 2 })
    expect(plus!.attributes('disabled')).toBeDefined()
  })
})

describe('SizeGuideModal', () => {
  const mountModal = (props: Record<string, unknown>) =>
    mount(SizeGuideModal, { props: { open: true, ...props }, global: { stubs: { Teleport: true, transition: false } } })

  it('mostra as medidas em cm e converte para polegadas', async () => {
    const wrapper = mountModal({})
    await flushPromises()
    const firstRow = () => wrapper.findAll('tbody tr')[0]!.text()
    expect(firstRow()).toContain('86–91')

    const inch = wrapper.findAll('button').find((b) => b.text() === 'IN')!
    await inch.trigger('click')
    expect(inch.attributes('aria-pressed')).toBe('true')
    expect(firstRow()).toContain('33,9–35,8')
  })

  it('destaca o tamanho selecionado', async () => {
    const wrapper = mountModal({ highlight: 'L' })
    await flushPromises()
    expect(wrapper.find('tr.is-highlight th').text()).toBe('L')
  })

  it('emite close ao clicar em Fechar', async () => {
    const wrapper = mountModal({})
    await flushPromises()
    await wrapper.find('button[aria-label="Fechar"]').trigger('click')
    expect(wrapper.emitted('close')).toHaveLength(1)
  })
})

describe('StarRating', () => {
  it('em modo leitura descreve a nota e preenche a largura proporcional', () => {
    const wrapper = mount(StarRating, { props: { modelValue: 4, readonly: true } })
    expect(wrapper.attributes('aria-label')).toBe('4.0 de 5 estrelas')
    expect(wrapper.find('.stars__row--filled').attributes('style')).toContain('width: 80%')
  })

  it('em modo interativo emite a estrela escolhida', async () => {
    const wrapper = mount(StarRating, { props: { modelValue: 5 } })
    await wrapper.findAll('input[type="radio"]')[2]!.trigger('change')
    expect(wrapper.emitted('update:modelValue')).toEqual([[3]])
  })
})

describe('OrderStatusBadge (labels)', () => {
  it('aceita etiquetas traduzidas', () => {
    const wrapper = mount(OrderStatusBadge, {
      props: {
        status: 'paid',
        labels: { pending: 'Pendente', paid: 'Paga', shipped: 'Expedida', cancelled: 'Cancelada' },
      },
    })
    expect(wrapper.text()).toBe('Paga')
  })
})

describe('OrderTracking (estado atual e cancelamento)', () => {
  it('marca o primeiro passo por concluir como atual', () => {
    const wrapper = mount(OrderTracking, {
      props: {
        steps: [
          { name: 'Registada', timestamp: 'a', isCompleted: true },
          { name: 'Paga', timestamp: 'b', isCompleted: false },
          { name: 'Expedida', timestamp: 'c', isCompleted: false },
        ],
      },
    })
    const current = wrapper.findAll('.tracking-step.current')
    expect(current).toHaveLength(1)
    expect(current[0]!.text()).toContain('Paga')
    expect(current[0]!.attributes('aria-current')).toBe('step')
  })

  it('assinala o último passo como falhado numa encomenda cancelada', () => {
    const wrapper = mount(OrderTracking, {
      props: {
        failed: true,
        steps: [
          { name: 'Registada', timestamp: 'a', isCompleted: true },
          { name: 'Cancelada', timestamp: 'b', isCompleted: true },
        ],
      },
    })
    const steps = wrapper.findAll('.tracking-step')
    expect(steps[1]!.classes()).toContain('failed')
    expect(steps[0]!.classes()).not.toContain('failed')
  })
})
