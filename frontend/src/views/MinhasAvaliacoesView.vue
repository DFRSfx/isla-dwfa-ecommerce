<script setup lang="ts">
/**
 * As minhas avaliações — ecrã do cliente (M2 · ponto 9, recurso Review).
 *
 * - Rota privada /conta/avaliacoes (meta.requiresAuth no router); a API recusa sem sessão (401).
 * - "Por avaliar": produtos de encomendas paid/shipped ainda não avaliados → formulário POST.
 * - "As minhas avaliações": lista com editar (PATCH) e apagar (DELETE com confirmação).
 * - Quatro estados por secção: a carregar · erro com "Tentar novamente" · vazio · dados.
 * - Erros 400 da API ao lado de cada campo (rating, product) com aria-invalid e aria-describedby.
 * - O produto é imutável após criação: aparece em modo só de leitura no formulário de edição.
 * Tudo pelo cliente tipado (api), com tipos gerados do OpenAPI.
 */
import { computed, onBeforeUnmount, reactive, ref, watch } from 'vue'
import { useRoute, useRouter, type LocationQueryRaw } from 'vue-router'
import { api, ApiError } from '@/api/client'
import type { components } from '@/api/schema'
import { useFetch } from '@/composables/useFetch'
import type { PatchedReviewRequest, Problem, ReviewRequest } from '@/types'

type Review = components['schemas']['Review']
type ReviewPage = components['schemas']['PaginatedReviewList']
type Order = components['schemas']['Order']

const route = useRoute()
const router = useRouter()

/* ---------- Paginação em "As minhas avaliações" (?page= no URL) ---------- */
const page = computed(() => {
  const n = Number(route.query.page)
  return Number.isInteger(n) && n > 1 ? n : 1
})

function setQuery(patch: LocationQueryRaw): void {
  const next: LocationQueryRaw = { ...route.query, ...patch }
  for (const key of Object.keys(next)) {
    if (next[key] === undefined || next[key] === '') delete next[key]
  }
  void router.replace({ query: next })
}

/* ---------- Avaliações do próprio ---------- */
async function loadReviews(): Promise<ReviewPage> {
  const { data, error, response } = await api.GET('/api/v1/reviews/', {
    params: {
      query: {
        mine: true,
        page: page.value > 1 ? page.value : undefined,
      },
    },
  })
  if (data === undefined) throw new ApiError(response.status, (error ?? null) as Problem | null)
  return data
}

const { data: reviewsData, status: reviewsStatus, error: reviewsError, reload: reloadReviews } = useFetch(loadReviews)
const reviews = computed<Review[]>(() => reviewsData.value?.results ?? [])

/* ---------- Encomendas completas para calcular "por avaliar" ---------- */
async function loadAllPaidOrders(): Promise<Order[]> {
  const allOrders: Order[] = []
  let currentPage = 1
  while (currentPage <= 10) {
    const { data, error, response } = await api.GET('/api/v1/orders/', {
      params: { query: { page: currentPage > 1 ? currentPage : undefined } },
    })
    if (data === undefined) throw new ApiError(response.status, (error ?? null) as Problem | null)
    allOrders.push(...data.results)
    if (!data.next) break
    currentPage++
  }
  return allOrders
}

const { data: ordersData, status: ordersStatus, error: ordersError, reload: reloadOrders } = useFetch(loadAllPaidOrders)

/* ---------- Conjunto completo de produtos já avaliados ---------- */
async function loadAllReviewedProductIds(): Promise<Set<number>> {
  const set = new Set<number>()
  let currentPage = 1
  while (currentPage <= 10) {
    const { data, error, response } = await api.GET('/api/v1/reviews/', {
      params: { query: { mine: true, page: currentPage > 1 ? currentPage : undefined } },
    })
    if (data === undefined) throw new ApiError(response.status, (error ?? null) as Problem | null)
    for (const r of data.results) set.add(r.product)
    if (!data.next) break
    currentPage++
  }
  return set
}

const { data: reviewedIdsData, reload: reloadReviewedIds } = useFetch(loadAllReviewedProductIds)

/** Produtos únicos de encomendas paid/shipped ainda não avaliados. */
const toReview = computed<{ productId: number; productName: string }[]>(() => {
  if (!ordersData.value) return []
  const reviewedProductIds = reviewedIdsData.value ?? new Set(reviews.value.map((r) => r.product))

  const seen = new Set<number>()
  const result: { productId: number; productName: string }[] = []

  for (const order of ordersData.value) {
    if (order.status !== 'paid' && order.status !== 'shipped') continue
    for (const item of order.items ?? []) {
      const pid = item.product
      if (!seen.has(pid) && !reviewedProductIds.has(pid)) {
        seen.add(pid)
        result.push({ productId: pid, productName: item.product_name ?? `Produto #${pid}` })
      }
    }
  }
  return result
})

/* ---------- Formulário de criação ---------- */
type CreateFields = 'rating' | 'product'

const emptyCreate = (productId: number) => ({
  productId,
  rating: '',
  title: '',
  comment: '',
})
const createForms = reactive<Record<number, ReturnType<typeof emptyCreate>>>({})
const createErrors = reactive<Record<number, Partial<Record<CreateFields | 'non_field_errors', string>>>>({})
const creating = ref<number | null>(null)
const createNotice = ref<string | null>(null)

function formFor(productId: number) {
  if (!(productId in createForms)) {
    createForms[productId] = emptyCreate(productId)
  }
  return createForms[productId]!
}

function firstMessage(value: unknown): string | null {
  if (Array.isArray(value) && value.length) return String(value[0])
  return typeof value === 'string' && value ? value : null
}

async function submitReview(productId: number): Promise<void> {
  if (creating.value !== null) return
  creating.value = productId
  createErrors[productId] = {}
  createNotice.value = null

  const form = formFor(productId)
  const payload: ReviewRequest = {
    product: productId,
    rating: Number(form.rating),
    title: form.title || undefined,
    comment: form.comment || undefined,
  }
  try {
    const { data: created, error: problem, response } = await api.POST('/api/v1/reviews/', {
      body: payload,
    })
    if (created) {
      createNotice.value = 'Avaliação submetida com sucesso!'
      delete createForms[productId]
      await Promise.all([reloadReviews(), reloadOrders(), reloadReviewedIds()])
      return
    }
    const body = (problem ?? null) as Problem | null
    const fields: CreateFields[] = ['rating', 'product']
    let anyField = false
    for (const key of fields) {
      const msg = firstMessage((body as Record<string, unknown> | null)?.[key])
      if (msg) {
        createErrors[productId] = { ...createErrors[productId], [key]: msg }
        anyField = true
      }
    }
    if (!anyField) {
      createErrors[productId] = {
        non_field_errors: (body as Record<string, unknown> | null)?.['detail'] as string
          ?? `Erro ${response.status} ao criar a avaliação.`,
      }
    }
  } catch {
    createErrors[productId] = { non_field_errors: 'Sem ligação ao servidor.' }
  } finally {
    creating.value = null
  }
}

/* ---------- Editar avaliação ---------- */
type EditFields = 'rating' | 'product'

const editing = ref<number | null>(null)
const editForm = reactive({ rating: '', title: '', comment: '' })
const editErrors = reactive<Partial<Record<EditFields | 'non_field_errors', string>>>({})
const editNotice = ref<string | null>(null)
const saving = ref(false)

function startEdit(review: Review): void {
  editing.value = review.id
  editForm.rating = String(review.rating)
  editForm.title = review.title ?? ''
  editForm.comment = review.comment ?? ''
  Object.keys(editErrors).forEach((k) => delete (editErrors as Record<string, unknown>)[k])
  editNotice.value = null
  deleteError.value = null
}

function cancelEdit(): void {
  editing.value = null
}

async function saveEdit(id: number): Promise<void> {
  if (saving.value) return
  saving.value = true
  Object.keys(editErrors).forEach((k) => delete (editErrors as Record<string, unknown>)[k])
  editNotice.value = null
  deleteError.value = null

  const payload: PatchedReviewRequest = {
    rating: Number(editForm.rating),
    title: editForm.title,
    comment: editForm.comment,
  }
  try {
    const { data: updated, error: problem, response } = await api.PATCH('/api/v1/reviews/{id}/', {
      params: { path: { id } },
      body: payload,
    })
    if (updated) {
      editNotice.value = 'Avaliação atualizada.'
      editing.value = null
      await reloadReviews()
      return
    }
    const body = (problem ?? null) as Problem | null
    const fields: EditFields[] = ['rating', 'product']
    let anyField = false
    for (const key of fields) {
      const msg = firstMessage((body as Record<string, unknown> | null)?.[key])
      if (msg) {
        (editErrors as Record<string, string>)[key] = msg
        anyField = true
      }
    }
    if (!anyField) {
      editErrors.non_field_errors = (body as Record<string, unknown> | null)?.['detail'] as string
        ?? `Erro ${response.status} ao atualizar.`
    }
  } catch {
    editErrors.non_field_errors = 'Sem ligação ao servidor.'
  } finally {
    saving.value = false
  }
}

/* ---------- Apagar avaliação ---------- */
const confirmDeleteId = ref<number | null>(null)
const deleting = ref<number | null>(null)
const deleteError = ref<string | null>(null)

function onDialogKeydown(e: KeyboardEvent): void {
  if (e.key === 'Escape') cancelDelete()
}

watch(confirmDeleteId, (id) => {
  if (id !== null) document.addEventListener('keydown', onDialogKeydown)
  else document.removeEventListener('keydown', onDialogKeydown)
})

onBeforeUnmount(() => {
  document.removeEventListener('keydown', onDialogKeydown)
})

function askDelete(id: number): void {
  deleteError.value = null
  confirmDeleteId.value = id
}

function cancelDelete(): void {
  confirmDeleteId.value = null
}

async function confirmDelete(): Promise<void> {
  const id = confirmDeleteId.value
  if (id === null) return
  deleting.value = id
  confirmDeleteId.value = null
  deleteError.value = null
  editNotice.value = null
  try {
    const { error: problem, response } = await api.DELETE('/api/v1/reviews/{id}/', {
      params: { path: { id } },
    })
    if (!response.ok || problem) {
      deleteError.value =
        (problem as unknown as Problem | null)?.detail ?? `Erro ${response.status} ao apagar a avaliação.`
      return
    }
    editNotice.value = 'Avaliação apagada.'
    await Promise.all([reloadReviews(), reloadReviewedIds()])
  } catch {
    deleteError.value = 'Sem ligação ao servidor.'
  } finally {
    deleting.value = null
  }
}

/* ---------- Estrelas ---------- */
function starLabel(n: number): string {
  return `${n} estrela${n !== 1 ? 's' : ''}`
}
</script>

<template>
  <div class="avaliacoes container">
    <header class="avaliacoes__head">
      <p class="micro">Conta</p>
      <h1>As minhas avaliações</h1>
      <p class="muted">Avalia os produtos que compraste e gere as tuas avaliações.</p>
    </header>

    <div class="avaliacoes__layout">
      <!-- ---------- Por avaliar ---------- -->
      <section aria-labelledby="por-avaliar-title">
        <h2 id="por-avaliar-title" class="section__title">Por avaliar</h2>

        <p v-if="createNotice" class="notice section-feedback" role="status">
          {{ createNotice }}
        </p>

        <div
          v-if="(ordersStatus === 'loading' && !ordersData) || (reviewsStatus === 'loading' && !reviewsData)"
          class="state-block"
          aria-busy="true"
        >
          <p>A carregar…</p>
        </div>

        <div
          v-else-if="ordersStatus === 'error' || reviewsStatus === 'error'"
          class="state-block"
          role="alert"
        >
          <h3>Não foi possível carregar os dados</h3>
          <p>{{ ordersError ?? reviewsError }}</p>
          <button
            type="button"
            class="btn btn--secondary"
            @click="() => { void reloadOrders(); void reloadReviews() }"
          >
            Tentar novamente
          </button>
        </div>

        <div v-else-if="toReview.length === 0" class="state-block">
          <h3>Nada por avaliar</h3>
          <p>Ainda não tens produtos comprados por avaliar.</p>
        </div>

        <template v-else>
          <div v-for="item in toReview" :key="item.productId" class="card">
            <p class="card__product-name">{{ item.productName }}</p>
            <form
              class="form"
              novalidate
              @submit.prevent="() => submitReview(item.productId)"
            >
              <!-- Rating -->
              <div class="field">
                <span :id="`rating-label-${item.productId}`" class="field__label">Classificação</span>
                <div
                  class="stars-input"
                  role="radiogroup"
                  :aria-labelledby="`rating-label-${item.productId}`"
                  :aria-invalid="createErrors[item.productId]?.rating ? 'true' : 'false'"
                  :aria-describedby="createErrors[item.productId]?.rating ? `rating-err-${item.productId}` : undefined"
                >
                  <label
                    v-for="n in [1, 2, 3, 4, 5]"
                    :key="n"
                    :title="starLabel(n)"
                    class="star-label"
                  >
                    <input
                      type="radio"
                      :name="`rating-${item.productId}`"
                      :value="String(n)"
                      :aria-label="starLabel(n)"
                      class="sr-only"
                      :checked="formFor(item.productId).rating === String(n)"
                      @change="formFor(item.productId).rating = String(n)"
                    />
                    <span :class="['star', Number(formFor(item.productId).rating) >= n ? 'star--on' : '']" aria-hidden="true">★</span>
                  </label>
                </div>
                <span
                  v-if="createErrors[item.productId]?.rating"
                  :id="`rating-err-${item.productId}`"
                  class="field__error"
                >
                  {{ createErrors[item.productId]?.rating }}
                </span>
              </div>

              <!-- Título -->
              <div class="field">
                <label :for="`title-${item.productId}`">Título (opcional)</label>
                <input
                  :id="`title-${item.productId}`"
                  v-model="formFor(item.productId).title"
                  class="input"
                  type="text"
                  placeholder="Resume a tua opinião"
                />
              </div>

              <!-- Comentário -->
              <div class="field">
                <label :for="`comment-${item.productId}`">Comentário (opcional)</label>
                <textarea
                  :id="`comment-${item.productId}`"
                  v-model="formFor(item.productId).comment"
                  class="input textarea"
                  rows="3"
                  placeholder="Partilha a tua experiência com o produto"
                />
              </div>

              <!-- Erro de produto (regra de negócio) -->
              <p
                v-if="createErrors[item.productId]?.product"
                :id="`product-err-${item.productId}`"
                class="field__error"
                role="alert"
              >
                {{ createErrors[item.productId]?.product }}
              </p>

              <!-- Erro genérico -->
              <p
                v-if="createErrors[item.productId]?.non_field_errors"
                class="field__error"
                role="alert"
              >
                {{ createErrors[item.productId]?.non_field_errors }}
              </p>

              <button
                type="submit"
                class="btn btn--primary"
                :disabled="creating === item.productId"
              >
                {{ creating === item.productId ? 'A enviar…' : 'Publicar avaliação' }}
              </button>
            </form>
          </div>
        </template>
      </section>

      <!-- ---------- Avaliações feitas ---------- -->
      <section aria-labelledby="minhas-avaliacoes-title">
        <h2 id="minhas-avaliacoes-title" class="section__title">As minhas avaliações</h2>

        <p v-if="editNotice" class="notice section-feedback" role="status">
          {{ editNotice }}
        </p>
        <p v-if="deleteError" class="field__error section-feedback" role="alert">
          {{ deleteError }}
        </p>

        <div
          v-if="reviewsStatus === 'loading' && !reviewsData"
          class="state-block"
          aria-busy="true"
        >
          <p>A carregar avaliações…</p>
        </div>

        <div v-else-if="reviewsStatus === 'error'" class="state-block" role="alert">
          <h3>Não foi possível carregar as avaliações</h3>
          <p>{{ reviewsError }}</p>
          <button type="button" class="btn btn--secondary" @click="reloadReviews">
            Tentar novamente
          </button>
        </div>

        <div v-else-if="reviews.length === 0" class="state-block">
          <h3>Ainda não avaliaste nenhum produto</h3>
          <p>As tuas avaliações aparecem aqui depois de as publicares.</p>
        </div>

        <template v-else>
          <div v-for="review in reviews" :key="review.id" class="card">
            <!-- Modo de visualização -->
            <template v-if="editing !== review.id">
              <div class="review__header">
                <div class="review__meta">
                  <span class="review__product">{{ review.product_name }}</span>
                  <span class="review__stars" :aria-label="`${review.rating} de 5 estrelas`">
                    <span v-for="n in 5" :key="n" :class="['star', n <= (review.rating ?? 0) ? 'star--on' : '']" aria-hidden="true">★</span>
                  </span>
                </div>
                <div class="review__actions">
                  <button
                    type="button"
                    class="btn btn--secondary btn--sm"
                    @click="startEdit(review)"
                  >
                    Editar
                  </button>
                  <button
                    type="button"
                    class="btn btn--danger btn--sm"
                    :disabled="deleting === review.id"
                    @click="askDelete(review.id)"
                  >
                    {{ deleting === review.id ? 'A apagar…' : 'Apagar' }}
                  </button>
                </div>
              </div>
              <p v-if="review.title" class="review__title">{{ review.title }}</p>
              <p v-if="review.comment" class="review__comment muted">{{ review.comment }}</p>
            </template>

            <!-- Modo de edição -->
            <template v-else>
              <form class="form" novalidate @submit.prevent="() => saveEdit(review.id)">
                <!-- Produto: imutável na API, só leitura na interface -->
                <div class="field">
                  <span class="field__label">Produto</span>
                  <p class="input input--readonly">{{ review.product_name }}</p>
                  <small class="muted">O produto associado não pode ser alterado.</small>
                </div>

                <!-- Rating -->
                <div class="field">
                  <span id="edit-rating-label" class="field__label">Classificação</span>
                  <div
                    class="stars-input"
                    role="radiogroup"
                    aria-labelledby="edit-rating-label"
                    :aria-invalid="editErrors.rating ? 'true' : 'false'"
                    :aria-describedby="editErrors.rating ? 'edit-rating-err' : undefined"
                  >
                    <label
                      v-for="n in [1, 2, 3, 4, 5]"
                      :key="n"
                      :title="starLabel(n)"
                      class="star-label"
                    >
                      <input
                        type="radio"
                        name="edit-rating"
                        :value="String(n)"
                        :aria-label="starLabel(n)"
                        class="sr-only"
                        :checked="editForm.rating === String(n)"
                        @change="editForm.rating = String(n)"
                      />
                      <span :class="['star', Number(editForm.rating) >= n ? 'star--on' : '']" aria-hidden="true">★</span>
                    </label>
                  </div>
                  <span v-if="editErrors.rating" id="edit-rating-err" class="field__error">
                    {{ editErrors.rating }}
                  </span>
                </div>

                <!-- Título -->
                <div class="field">
                  <label for="edit-title">Título</label>
                  <input
                    id="edit-title"
                    v-model="editForm.title"
                    class="input"
                    type="text"
                  />
                </div>

                <!-- Comentário -->
                <div class="field">
                  <label for="edit-comment">Comentário</label>
                  <textarea
                    id="edit-comment"
                    v-model="editForm.comment"
                    class="input textarea"
                    rows="3"
                  />
                </div>

                <p v-if="editErrors.non_field_errors" class="field__error" role="alert">
                  {{ editErrors.non_field_errors }}
                </p>

                <div class="form__actions">
                  <button type="submit" class="btn btn--primary" :disabled="saving">
                    {{ saving ? 'A guardar…' : 'Guardar' }}
                  </button>
                  <button type="button" class="btn btn--secondary" @click="cancelEdit">
                    Cancelar
                  </button>
                </div>
              </form>
            </template>
          </div>

          <nav v-if="reviewsData && (reviewsData.previous || reviewsData.next)" class="pager" aria-label="Páginas">
            <button
              type="button"
              class="btn btn--secondary"
              :disabled="!reviewsData.previous"
              @click="setQuery({ page: page - 1 > 1 ? page - 1 : undefined })"
            >
              Anterior
            </button>
            <span class="num">Página {{ page }}</span>
            <button
              type="button"
              class="btn btn--secondary"
              :disabled="!reviewsData.next"
              @click="setQuery({ page: page + 1 })"
            >
              Seguinte
            </button>
          </nav>
        </template>
      </section>
    </div>

    <!-- ---------- Diálogo de confirmação de apagar ---------- -->
    <Teleport to="body">
      <div
        v-if="confirmDeleteId !== null"
        class="overlay"
        role="dialog"
        aria-modal="true"
        aria-labelledby="confirm-title"
        @click.self="cancelDelete"
      >
        <div class="confirm-dialog">
          <h2 id="confirm-title">Apagar avaliação?</h2>
          <p>Esta ação não pode ser desfeita.</p>
          <div class="confirm-dialog__actions">
            <button type="button" class="btn btn--danger" @click="confirmDelete">
              Apagar
            </button>
            <button type="button" class="btn btn--secondary" @click="cancelDelete">
              Cancelar
            </button>
          </div>
        </div>
      </div>
    </Teleport>
  </div>
</template>

<style scoped>
.avaliacoes {
  padding-block: var(--s-8, 48px);
}
.avaliacoes__head {
  margin-bottom: var(--s-6, 32px);
}
.avaliacoes__head h1 {
  margin: 4px 0 8px;
}
.avaliacoes__layout {
  display: grid;
  gap: var(--s-8, 48px);
  grid-template-columns: minmax(0, 1fr);
}
@media (min-width: 960px) {
  .avaliacoes__layout {
    grid-template-columns: minmax(0, 1fr) minmax(0, 1fr);
  }
}
.section__title {
  font-size: 18px;
  font-weight: 700;
  margin-bottom: 16px;
  border-bottom: 1px solid var(--c-border);
  padding-bottom: 8px;
}
.state-block {
  padding: 32px 0;
}
.card {
  border: 1px solid var(--c-border);
  border-radius: var(--r-md, 8px);
  padding: 20px;
  margin-bottom: 16px;
  background: var(--c-surface);
}
.card__product-name {
  font-weight: 700;
  margin-bottom: 12px;
}
.form {
  display: grid;
  gap: 14px;
}
.form__actions {
  display: flex;
  gap: 8px;
}
.field {
  display: grid;
  gap: 6px;
}
.field label,
.field__label {
  font-weight: 600;
  font-size: 14px;
}
.section-feedback {
  margin-bottom: 16px;
}
.textarea {
  resize: vertical;
  min-height: 80px;
}
.input--readonly {
  padding: 8px 12px;
  border: 1px solid var(--c-border);
  border-radius: var(--r-sm, 4px);
  background: var(--c-sunken);
  color: var(--c-muted);
  margin: 0;
}
.stars-input {
  display: flex;
  gap: 4px;
}
.star-label {
  cursor: pointer;
}
.star {
  font-size: 24px;
  color: var(--c-border);
  transition: color var(--d-fast) var(--ease-std);
}
.star--on {
  color: #f59e0b;
}
.star-label:hover .star,
.star-label:focus-within .star {
  color: #f59e0b;
}
.review__header {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 12px;
  margin-bottom: 8px;
}
.review__meta {
  display: flex;
  flex-direction: column;
  gap: 4px;
}
.review__product {
  font-weight: 600;
}
.review__stars {
  font-size: 18px;
}
.review__actions {
  display: flex;
  gap: 8px;
  flex-shrink: 0;
}
.review__title {
  font-weight: 600;
  margin-bottom: 4px;
}
.review__comment {
  font-size: 14px;
}
.btn--sm {
  padding: 4px 10px;
  font-size: 13px;
}
.btn--danger {
  background: var(--c-ruby, #dc2626);
  color: #fff;
  border: none;
}
.btn--danger:hover:not(:disabled) {
  background: #b91c1c;
}
.pager {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-top: 16px;
}
.notice {
  color: var(--c-emerald, #059669);
}
/* Overlay de confirmação */
.overlay {
  position: fixed;
  inset: 0;
  background: rgba(0, 0, 0, 0.5);
  display: grid;
  place-items: center;
  z-index: 100;
}
.confirm-dialog {
  background: var(--c-surface);
  border: 1px solid var(--c-border);
  border-radius: var(--r-md, 8px);
  padding: 32px;
  max-width: 400px;
  width: 90%;
}
.confirm-dialog h2 {
  margin-bottom: 8px;
}
.confirm-dialog p {
  color: var(--c-muted);
  margin-bottom: 24px;
}
.confirm-dialog__actions {
  display: flex;
  gap: 8px;
  justify-content: flex-end;
}
</style>
