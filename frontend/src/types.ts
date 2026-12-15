/**
 * Tipos da API: só aliases dos tipos gerados do OpenAPI (src/api/schema.d.ts).
 *
 * Nenhum tipo da API é escrito à mão aqui (M2 · ponto 2). Se um campo mudar num serializer:
 *   uv run python manage.py spectacular --file schema.yaml
 *   cd frontend && npm run openapi:generate
 * e o `npm run type-check` falha onde a SPA usar o campo antigo. O CI verifica os dois passos.
 */
import type { components, paths } from '@/api/schema'

type Schemas = components['schemas']

export type ApiPaths = paths

export type Product = Schemas['Product']
export type Category = Schemas['Category']
export type Order = Schemas['Order']
export type OrderItem = Schemas['OrderItem']
export type OrderStatus = Schemas['OrderStatusEnum']
export type Payment = Schemas['Payment']
export type Review = Schemas['Review']
export type Me = Schemas['Me']
export type Coupon = Schemas['Coupon']
export type CouponValidation = Schemas['CouponValidateResponse']
export type FeaturedCoupon = Schemas['FeaturedCoupon']

/** Tipos de pedido para o recurso Review (gerados com COMPONENT_SPLIT_REQUEST). */
export type ReviewRequest = Schemas['ReviewRequest']
export type PatchedReviewRequest = Schemas['PatchedReviewRequest']

/** Resposta de POST /auth/token/ (login). */
export type TokenPair = Schemas['TokenObtainPair']
/** Resposta de POST /auth/token/refresh/ (com rotação, traz um refresh novo). */
export type TokenRefreshResponse = Schemas['TokenRefresh']

/** Corpo de erro RFC 9457 (application/problem+json), declarado no OpenAPI. */
export type Problem = Schemas['Problem']

/** Tarefas assíncronas Celery (202 Accepted + polling de progresso). */
export type TaskAccepted = Schemas['TaskAccepted']
export type TaskStatus = Schemas['TaskStatus']

/* Envelopes do PageNumberPagination, um por recurso, como o OpenAPI os gera. */
export type ProductPage = Schemas['PaginatedProductList']
export type CategoryPage = Schemas['PaginatedCategoryList']
export type OrderPage = Schemas['PaginatedOrderList']
export type ReviewPage = Schemas['PaginatedReviewList']
export type CouponPage = Schemas['PaginatedCouponList']
