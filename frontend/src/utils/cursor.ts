/** Elementos onde o cursor nativo tem de mandar: o disco editorial nunca aparece por cima. */
const NATIVE_CURSOR = 'input, textarea, select, button, [role="button"], [contenteditable="true"]'

/**
 * Rótulo do cursor editorial para o elemento debaixo do ponteiro, ou `null` quando não
 * deve aparecer. O rótulo vem do `data-cursor` mais próximo; um botão ou campo entre o
 * alvo e essa zona (ex.: a adição rápida dentro do card) desliga-o.
 */
export function cursorLabelFor(target: EventTarget | null): string | null {
  if (!(target instanceof Element)) return null
  const zone = target.closest<HTMLElement>('[data-cursor]')
  if (!zone) return null
  const control = target.closest(NATIVE_CURSOR)
  if (control && zone.contains(control) && control !== zone) return null
  const label = zone.dataset.cursor?.trim()
  return label ? label : null
}
