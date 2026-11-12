import { ref } from 'vue'
import { useCartStore, MAX_LINE_QTY, type CartItem } from '@/stores/cart'
import { useToastStore } from '@/stores/toast'
import type { Product } from '@/types'
import type { Size } from '@/utils/product'

/**
 * Cart actions with user feedback. The cart store stays a pure data store;
 * everything the user sees about a change (toasts, undo) lives here.
 */
export function useBagActions() {
  const cart = useCartStore()
  const toast = useToastStore()

  /** Adds to the bag and confirms with a toast. Returns true when something was added. */
  function add(product: Product, size: Size, qty = 1): boolean {
    const before = cart.items.find((i) => i.product.id === product.id && i.size === size)?.quantity ?? 0
    const added = cart.addItem(product, size, qty)

    if (added) {
      toast.show({
        tone: 'success',
        title: 'Adicionado ao saco',
        message: `${product.name} · Tamanho ${size}`,
        action: { label: 'Ver saco', run: () => cart.open() },
      })
      return true
    }

    const stock = product.stock ?? 0
    toast.show({
      tone: 'error',
      title: stock <= 0 ? 'Artigo esgotado' : 'Quantidade máxima atingida',
      message:
        stock <= 0
          ? product.name
          : `Já tens ${before} no saco (máximo ${Math.min(stock, MAX_LINE_QTY)}).`,
    })
    return false
  }

  /** Removes a line and offers to undo it. */
  function remove(index: number): void {
    const item = cart.items[index]
    if (!item) return
    const snapshot: CartItem = { ...item, product: { ...item.product } }
    cart.removeItem(index)
    toast.show({
      tone: 'info',
      title: 'Artigo removido',
      message: `${snapshot.product.name} · Tamanho ${snapshot.size}`,
      action: { label: 'Anular', run: () => cart.restoreItem(index, snapshot) },
      duration: 6000,
    })
  }

  return { add, remove }
}

/**
 * Two-step removal: `ask` opens the confirmation for a line, `confirm` removes it
 * (with undo), `cancel` closes. `pending` drives <RemoveItemDialog :item>.
 */
export function useConfirmRemove() {
  const cart = useCartStore()
  const { remove } = useBagActions()
  const pending = ref<CartItem | null>(null)

  function ask(index: number): void {
    pending.value = cart.items[index] ?? null
  }

  function confirm(): void {
    const item = pending.value
    pending.value = null
    if (!item) return
    // Re-resolve the index: the list may have changed while the dialog was open.
    const index = cart.items.findIndex(
      (i) => i.product.id === item.product.id && i.size === item.size,
    )
    if (index >= 0) remove(index)
  }

  function cancel(): void {
    pending.value = null
  }

  return { pending, ask, confirm, cancel }
}
