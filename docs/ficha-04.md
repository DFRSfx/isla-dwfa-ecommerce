# Ficha 04 — A SPA Vue autenticada

SPA em `frontend/` (Vue 3 + TypeScript estrito + Vite + Vue Router + Pinia), no mesmo repositório da API Django.
Como correr e o que está lá: [`frontend/README.md`](../frontend/README.md). Decisões: [`docs/decisions.md`](decisions.md), na secção "Ficha 04".

## Perguntas de reflexão

1. **Sem o guard**, a SPA mostra o ecrã de `/orders`, mas sem dados. `GET /api/v1/orders/` sem Bearer dá `401`, e a encomenda de outro cliente dá `404` (o `get_queryset` filtra por `customer__user`). O `curl` vê exatamente o mesmo.
   Os dados estão protegidos pela API (`IsAuthenticated`, `get_queryset`, `IsOwnerOrGestor`), não pelo browser, que é código do utilizador.
   O guard existe por UX: evita um ecrã que ia falhar e leva o utilizador ao login com `?next=` para voltar ao sítio certo.
2. **O DRF envia `DecimalField` como string** porque o JSON só tem `number` em vírgula flutuante binária (IEEE 754), que não representa `9.90` exatamente.
   Em `number`, somas de dinheiro acumulam erros (`0.1 + 0.2 = 0.30000000000000004`) e arredondamentos que já não coincidem com o servidor.
   A aritmética de dinheiro vive no servidor, com `Decimal`/`numeric` (`unit_price` e `total` são `read_only`). A SPA só mostra uma estimativa, calculada em cêntimos inteiros (`utils/format.ts`), e o total que vale é o que a API devolve.

## Requisitos → onde → prova

Todos os testes correm com `npm run test:unit` (18 ficheiros, 103 testes) e `uv run pytest` (108 testes).

### Parte 1 — lista e detalhe

| Requisito | Onde | Prova |
|---|---|---|
| Scaffold TS · Router · Pinia · Vitest · ESLint/oxlint · Prettier; `.env.example` commitado, `.env` ignorado; `ImportMetaEnv` tipado | `frontend/`, `frontend/env.d.ts`, `frontend/.gitignore` | `git check-ignore frontend/.env` |
| `Category`, `Product` (`price: string`), `Paginated<T>`, `Problem` (RFC 9457) | `src/types.ts` (aliases dos tipos gerados) | `npm run type-check` |
| `get<T>(path, query?)` sobre `fetch`, `Accept: application/json`, `res.ok`, `ApiError` com o Problem Details | `src/api/client.ts` | `apiClient.spec.ts` |
| `useFetch`: três estados + `reload`, re-executado por `watchEffect`, sem respostas fora de ordem | `src/composables/useFetch.ts` | `useFetch.spec.ts` (4 testes) |
| Lista com `?search=`, `?page=` (e `?category=`, `?ordering=`) no `route.query`; Next/Previous a partir de `data.next`/`data.previous` | `src/views/ProductsView.vue` | recarregar mantém pesquisa e página |
| `ProductCard`: `defineProps<{ product: Product }>()`, `defineEmits<{ select: [id: number] }>()` | `src/components/ProductCard.vue` | `ProductCard.spec.ts`: `<b>` aparece como texto; o clique emite `select` com o id |
| `/` → `/products`; `/products/:id(\d+)` com `props: true` e import lazy; `NotFoundView` no catch-all | `src/router/index.ts` | chunk `ProductView-*.js` próprio em `dist/` |
| Detalhe com `defineProps<{ id: string }>()`, `attributes` (JSONB) num `<dl>`, 404 da API como erro | `src/views/ProductView.vue` | `ProductView.spec.ts`: `/products/99999` → "Artigo não encontrado"; `<dt>`/`<dd>` por chave |
| Seed da verificação: 40 produtos, `SKU-0000` → 10, `ana` com 10 encomendas | `shop/management/commands/seed.py` | `shop/tests/test_seed.py` (seed corrido duas vezes) |

### Parte 2 — login, estado e formulários

| Requisito | Onde | Prova |
|---|---|---|
| 2.1 Tipos gerados do OpenAPI; `createClient<paths>` com middleware Bearer | `src/api/schema.d.ts`, `src/api/client.ts` | `apiClient.spec.ts`: `query: { search }` compila e `query: { foo: 1 }` não compila (`@ts-expect-error` verificado pelo `vue-tsc`) |
| 2.2 Store: `access` só em memória, `refresh` em `localStorage`, `user` de `/me/`, `isLoggedIn`/`isGestor` | `src/stores/auth.ts` | `authStore.spec.ts`: `login()` guarda o refresh e carrega o `user` |
| 2.2 `refreshAccess()` com rotação; um único refresh partilhado por pedidos simultâneos; 429 não termina a sessão | `src/stores/auth.ts` | `authStore.spec.ts` (5 testes) |
| 2.2 Bearer em todos os pedidos; a um 401 renova **uma vez** e repete (também em POST, com o corpo intacto) | `src/api/client.ts` | `apiClient.spec.ts` |
| 2.2 Renovação falhada → `logout` + `/login?next=…` | `src/stores/auth.ts` (`onSessionExpired`), `src/router/index.ts` | `routerGuard.spec.ts` |
| 2.2 No arranque (F5), repõe a sessão antes de mostrar o ecrã | `auth.init()` em `App.vue` e no guard | `routerGuard.spec.ts`: refresh lento não manda para o login |
| 2.3 Login: `v-model`, `@submit.prevent`, estado a enviar, 401 → "credenciais inválidas", 429 → "demasiadas tentativas", depois `next ?? '/orders'` | `src/views/LoginView.vue` | `LoginView.spec.ts` (5 testes, incluindo open redirect) |
| 2.3 `meta: { requiresAuth: true }` + `beforeEach` → `{ name: 'login', query: { next } }`; Logout quando `isLoggedIn` | `src/router/index.ts`, `src/components/AccountMenu.vue` | `routerGuard.spec.ts` |
| 2.4 As minhas encomendas: badge por estado, Pagar nas `pending` → `/pay/`, o 409 como mensagem | `src/views/OrdersView.vue` | `OrdersView.spec.ts`: pagar recarrega; o 409 aparece e a lista mantém-se |
| 2.4 Nova encomenda com `items` aninhados num só `POST`; total em `computed` só para mostrar | `src/views/NewOrderView.vue` | `NewOrderView.spec.ts` |
| 2.4 Erros 400 **ao lado do campo**: morada, cupão e `items[i].quantity` na linha do produto | `src/views/NewOrderView.vue`, `core/exceptions.py` | `NewOrderView.spec.ts`: "Only 3 in stock." na linha certa; `test_rfc9457.py`: `invalid_params` com `items[1].quantity` |
| 2.4 `OrderStatusBadge` com `defineProps<{ status: OrderStatus }>()`; `OrderStatus` é literal union | `src/components/OrderStatusBadge.vue` | `OrderStatusBadge.spec.ts`: um teste por estado |
| 2.5 ≥ 4 testes: ProductCard, store, LoginView 401, OrderStatusBadge | `src/tests/` | 103 testes |

O badge usa `Record<OrderStatus, string>` em vez de um `switch` sem `default`. O efeito é o mesmo e a verificação acontece no compilador: acrescentar um estado à union sem lhe dar texto é erro de `vue-tsc`.

A "Nova encomenda" é o checkout do saco: as linhas `{ product, quantity }` vêm do `cart` (Pinia) e vários tamanhos do mesmo produto juntam-se numa linha antes do `POST`, porque a API não aceita produtos repetidos.

### Parte 3 — opcional

`useDebounce` (300 ms) na pesquisa, em vez de `.lazy`, e filtro de categorias (`CategoryChips.vue`, alimentado por `/api/v1/categories/`, escreve `?category=` no URL), mais ordenação por `?ordering=`. Testes: `useDebounce.spec.ts` e `CategoryChips.spec.ts`.

## Correções feitas depois da primeira tag

Feitas antes do prazo e com a tag `ficha-04` movida para o commit final:

- `invalid_params` mostrava `repr` do Python e entradas `{}` em erros aninhados; agora gera `items[1].quantity`.
- Erro de stock aparecia só no topo do checkout; agora aparece na linha do produto.
- Uma renovação recusada deixava o utilizador num ecrã protegido partido; agora vai para `/login?next=`.
- O retry do `openapi-fetch` reutilizava um corpo de POST já lido.
- O seed procurava encomendas por `id=i` (podia passar encomendas da `ana` para outro cliente), falhava ao correr duas vezes e punha `49.99` fixo nos pagamentos.
- Com `--reuse-db`, a 2.ª execução local dos testes perdia o grupo `gestores` (flush dos testes de concorrência).
- As respostas de erro reais saíam com `Content-Type: application/json`, porque o DRF reescreve o cabeçalho ao renderizar e o teste antigo não renderizava. Agora saem com `application/problem+json`, com testes de integração via `APIClient`.
- O DRF devolve os erros de `items` como `{"1": {...}}` (só as posições que falham), não como lista; o checkout passou a ler esse formato.

## Verificação na app real (API na 8000 + SPA no Vite, depois de `manage.py seed`)

| Passo da ficha | Resultado |
|---|---|
| `/products` e pesquisa `SKU-0000` | 40 produtos, 20 por página; `SKU-0000` → 10 |
| `/orders` sem sessão | `/login?next=/orders` |
| Login `ana` / `pass1234` | volta a `/orders` com "10 encomendas"; o `localStorage` só tem `refresh` |
| Pagar uma `pending` | passa a "PAGA" e mostra "Pagamento da encomenda #… confirmado." |
| Pagar outra vez (API) | `409`, `application/problem+json`, `detail` com o estado atual |
| Quantidade acima do stock (o stock baixou depois de o artigo entrar no saco) | `400`; "Only 1 in stock." por baixo da quantidade dessa linha (`role="alert"`), mais o aviso no topo |
| Consola | sem erros de JS; só os 400/409 provocados de propósito |

## Comandos (todos verdes no commit da tag)

```bash
cd frontend && npm run type-check && npm run lint && npm run test:unit && npm run build
uv run pytest && uv run ruff check . && uv run ruff format --check . && uv run python manage.py makemigrations --check --dry-run
```
