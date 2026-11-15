import { describe, it, expect, vi, afterEach } from 'vitest'
import { defineComponent, h, withDirectives } from 'vue'
import { mount } from '@vue/test-utils'
import {
  canAnimate,
  getLenis,
  hasFinePointer,
  initSmoothScroll,
  prefersReducedMotion,
  scrollToTarget,
  setScrollLocked,
  smoothScrollAllowed,
} from '@/utils/motion'
import { isBelowFold, revealOptions, vParallax, vReveal } from '@/directives/motion'
import { cursorLabelFor } from '@/utils/cursor'

/** matchMedia que responde `true` só às queries indicadas. */
function mockMedia(matching: string[]) {
  vi.stubGlobal(
    'matchMedia',
    vi.fn<(query: string) => MediaQueryList>((query) => ({
      matches: matching.includes(query),
      media: query,
      onchange: null,
      addListener: () => {},
      removeListener: () => {},
      addEventListener: () => {},
      removeEventListener: () => {},
      dispatchEvent: () => false,
    })),
  )
}

const FINE = '(hover: hover) and (pointer: fine)'
const REDUCED = '(prefers-reduced-motion: reduce)'

class FakeIntersectionObserver {
  observe(): void {}
  disconnect(): void {}
}

afterEach(() => {
  vi.unstubAllGlobals()
  vi.restoreAllMocks()
})

describe('utils/motion (quando há motion)', () => {
  it('em touch (sem ponteiro fino) o scroll suave não se aplica e o Lenis nunca é criado', async () => {
    mockMedia([])
    expect(hasFinePointer()).toBe(false)
    expect(smoothScrollAllowed()).toBe(false)
    await expect(initSmoothScroll()).resolves.toBeNull()
    expect(getLenis()).toBeNull()
  })

  it('prefers-reduced-motion desliga o scroll suave mesmo com rato', async () => {
    mockMedia([FINE, REDUCED])
    expect(prefersReducedMotion()).toBe(true)
    expect(smoothScrollAllowed()).toBe(false)
    await expect(initSmoothScroll()).resolves.toBeNull()
  })

  it('canAnimate exige IntersectionObserver e respeita prefers-reduced-motion', () => {
    mockMedia([])
    expect(canAnimate()).toBe(false) // jsdom não tem IntersectionObserver

    vi.stubGlobal('IntersectionObserver', FakeIntersectionObserver)
    expect(canAnimate()).toBe(true)

    mockMedia([REDUCED])
    expect(canAnimate()).toBe(false)
  })

  it('setScrollLocked é seguro sem Lenis (overlays abrem antes de o motor carregar)', () => {
    expect(() => {
      setScrollLocked(true)
      setScrollLocked(false)
    }).not.toThrow()
  })

  it('scrollToTarget sem Lenis usa o scroll nativo, instantâneo com reduced motion', () => {
    const scrollTo = vi.fn<(options: ScrollToOptions) => void>()
    vi.stubGlobal('scrollTo', scrollTo)

    mockMedia([])
    scrollToTarget(300)
    expect(scrollTo).toHaveBeenLastCalledWith({ top: 300, behavior: 'smooth' })

    mockMedia([REDUCED])
    scrollToTarget(120, -20)
    expect(scrollTo).toHaveBeenLastCalledWith({ top: 120, behavior: 'auto' })
  })
})

describe('diretivas v-reveal e v-parallax', () => {
  it('revealOptions aceita nada, um tipo ou um objeto', () => {
    expect(revealOptions(undefined)).toEqual({ kind: 'up', delay: 0 })
    expect(revealOptions('lines')).toEqual({ kind: 'lines', delay: 0 })
    expect(revealOptions({ kind: 'wipe', delay: 0.2 })).toEqual({ kind: 'wipe', delay: 0.2 })
    expect(revealOptions({ delay: -1 })).toEqual({ kind: 'up', delay: 0 })
  })

  it('isBelowFold só marca o que ainda não está à vista', () => {
    expect(isBelowFold(100, 800)).toBe(false)
    expect(isBelowFold(735, 800)).toBe(false)
    expect(isBelowFold(736, 800)).toBe(true)
    expect(isBelowFold(1400, 800)).toBe(true)
  })

  const Revealed = defineComponent({
    setup: () => () =>
      h('div', [
        withDirectives(h('p', { class: 'reveal' }, 'Texto sempre legível'), [[vReveal, 'lines']]),
        withDirectives(h('img', { class: 'drift', alt: '' }), [[vParallax, 6]]),
      ]),
  })

  it('sem motion disponível o conteúdo fica visível e intocado', () => {
    mockMedia([])
    const wrapper = mount(Revealed)
    const p = wrapper.find('.reveal')
    expect(p.text()).toBe('Texto sempre legível')
    expect(p.attributes('style')).toBeUndefined()
    expect(p.attributes('data-reveal-ready')).toBeUndefined()
    expect(wrapper.find('.drift').attributes('style')).toBeUndefined()
    wrapper.unmount()
  })

  it('com prefers-reduced-motion nada é escondido, mesmo abaixo da dobra', () => {
    vi.stubGlobal('IntersectionObserver', FakeIntersectionObserver)
    mockMedia([FINE, REDUCED])
    vi.spyOn(HTMLElement.prototype, 'getBoundingClientRect').mockReturnValue({
      top: 5000,
      bottom: 5100,
      left: 0,
      right: 100,
      width: 100,
      height: 100,
      x: 0,
      y: 5000,
      toJSON: () => ({}),
    })
    const wrapper = mount(Revealed)
    expect(wrapper.find('.reveal').attributes('style')).toBeUndefined()
    expect(wrapper.find('.reveal').attributes('data-reveal-ready')).toBeUndefined()
    wrapper.unmount()
  })
})

describe('cursor editorial (cursorLabelFor)', () => {
  function build(html: string): HTMLElement {
    const root = document.createElement('div')
    root.innerHTML = html
    return root
  }

  it('devolve o rótulo da zona data-cursor mais próxima', () => {
    const root = build('<div data-cursor="Ver"><span class="figure">peça</span></div>')
    expect(cursorLabelFor(root.querySelector('.figure'))).toBe('Ver')
  })

  it('não aparece por cima de botões e campos dentro da zona (cursor nativo manda)', () => {
    const root = build(
      '<div data-cursor="Ver"><button class="size"><span>L</span></button><input class="field" /></div>',
    )
    expect(cursorLabelFor(root.querySelector('.size span'))).toBeNull()
    expect(cursorLabelFor(root.querySelector('.field'))).toBeNull()
  })

  it('fora de qualquer zona, com rótulo vazio ou sem alvo devolve null', () => {
    const root = build('<p class="out">texto</p><div data-cursor=" "><i class="blank"></i></div>')
    expect(cursorLabelFor(root.querySelector('.out'))).toBeNull()
    expect(cursorLabelFor(root.querySelector('.blank'))).toBeNull()
    expect(cursorLabelFor(null)).toBeNull()
  })
})
