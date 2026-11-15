/**
 * Texto editorial da marca que ainda NÃO existe.
 *
 * Tudo o que está entre `[[ ]]` é um placeholder para a equipa preencher com conteúdo
 * real — não inventar histórias, prémios, números nem testemunhos. Enquanto um campo
 * tiver `[[`, a loja mostra-o tal e qual, para ser impossível publicá-lo por engano.
 *
 * Brand copy still to be written: anything inside `[[ ]]` is an editable placeholder.
 */
export const EDITORIAL = {
  /** Interlúdio a meio do catálogo: uma frase grande, tipo destaque de revista. */
  interlude: '[[TEXTO DA MARCA — uma frase sobre a coleção, o tecido ou o atelier]]',
  /** Linha pequena por baixo do interlúdio. */
  interludeNote: '[[NOTA — por exemplo estação, local de confeção ou autoria]]',
} as const

/** `true` enquanto o texto ainda for um placeholder por preencher. */
export function isPlaceholder(text: string): boolean {
  return text.includes('[[')
}
