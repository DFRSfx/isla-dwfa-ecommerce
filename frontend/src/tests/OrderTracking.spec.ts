import { describe, it, expect } from 'vitest'
import { mount } from '@vue/test-utils'
import OrderTracking from '@/components/OrderTracking.vue'
import type { OrderTrackingStep } from '@/utils/orderTracking'

describe('OrderTracking', () => {
  it('mostra mensagem padrão quando não há passos de rastreio', () => {
    const wrapper = mount(OrderTracking, {
      props: { steps: [] },
    })
    expect(wrapper.text()).toContain('This order has no tracking information.')
  })

  it('permite customizar a mensagem de estado vazio', () => {
    const wrapper = mount(OrderTracking, {
      props: {
        steps: [],
        emptyText: 'Sem informação de rastreio.',
      },
    })
    expect(wrapper.text()).toContain('Sem informação de rastreio.')
  })

  it('renderiza os passos de rastreio com ícones de concluído e pendente', () => {
    const steps: OrderTrackingStep[] = [
      {
        name: 'Encomenda Registada',
        timestamp: '11/11/2026, 10:00',
        isCompleted: true,
      },
      {
        name: 'Pagamento Confirmado',
        timestamp: '11/11/2026, 10:05',
        isCompleted: true,
      },
      {
        name: 'Expedida e em Trânsito',
        timestamp: 'A aguardar expedição',
        isCompleted: false,
      },
    ]

    const wrapper = mount(OrderTracking, {
      props: { steps },
    })

    // Step names and timestamps
    expect(wrapper.text()).toContain('Encomenda Registada')
    expect(wrapper.text()).toContain('11/11/2026, 10:00')
    expect(wrapper.text()).toContain('Pagamento Confirmado')
    expect(wrapper.text()).toContain('Expedida e em Trânsito')

    // Indicators
    const completedIcons = wrapper.findAll('.tracking-icon.completed')
    const pendingIcons = wrapper.findAll('.tracking-icon.pending')
    expect(completedIcons.length).toBe(2)
    expect(pendingIcons.length).toBe(1)

    // Connector lines between 3 steps = 2 lines
    const lines = wrapper.findAll('.tracking-line')
    expect(lines.length).toBe(2)
    // First line connects to step 1 (completed) -> line is completed
    expect(lines[0]!.classes()).toContain('completed')
    // Second line connects to step 2 (not completed) -> line is pending
    expect(lines[1]!.classes()).toContain('pending')
  })
})
