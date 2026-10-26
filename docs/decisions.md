# Decisões · Decisions

PT: uma linha por decisão — o quê, porquê, alternativa rejeitada. Cresce ficha a ficha; o M1/M2/M3 avaliam este ficheiro.
EN: one line per decision — what, why, rejected alternative. Grows ficha by ficha; M1/M2/M3 grade this file.

## Esqueleto · Skeleton

- **`AUTH_USER_MODEL = "accounts.User"` desde o dia zero** — trocar depois da primeira migração obriga a reescrever o histórico; um `AbstractUser` vazio não custa nada. · Declared on day zero; swapping later means rewriting migration history; an empty `AbstractUser` is free.
- **Settings por ambiente (`base/dev/test/prod`) com `django-environ`** — o mesmo código em todos os ambientes, só as variáveis mudam (12-factor); segredos fora do git. · Same code everywhere, only env vars change; secrets stay out of git.
- **`/api/health/` devolve 503, não 500, com a base de dados em baixo** — é o código que um load balancer lê como "tira esta instância de rotação". · 503 is what a load balancer reads as "take this instance out of rotation".

## Ficha 02 — modelos · models

- **`on_delete=models.PROTECT` em `Product.category` e `Order.customer`** — protege o histórico financeiro e relacional contra eliminações acidentais em cascata; alternativa rejeitada: `CASCADE` que apagaria produtos e encomendas históricas.
- **`UniqueConstraint(fields=["order", "product"])` em `OrderItem`** — garante ao nível do motor relacional que uma encomenda não tem linhas duplicadas para o mesmo produto; alternativa rejeitada: validar apenas na aplicação, sujeita a concorrência e escritas diretas.
- **`JSONField` em `Payment.metadata` (sim)** — armazena payloads e metadados dinâmicos e heterogéneos de gateways de pagamento (Stripe, MB Way); alternativa rejeitada: esquema rígido em tabelas próprias para cada PSP com migrações constantes.

## Ficha 02 — API

- **`read_only_fields` em `unit_price` (`OrderItemSerializer`) e `status` (`OrderSerializer`)** — garante que preços são fixados pelo catálogo e transições de estado ocorrem apenas via endpoint de ação `/pay/`; alternativa rejeitada: permitir escrita de valores sensíveis pelo cliente HTTP.
- **`PageNumberPagination` com `PAGE_SIZE = 20` como paginação padrão** — fornece a paginação numerada clássica e previsível ideal para frontends web e catálogo de produtos; alternativa rejeitada: endpoints sem paginação com risco de payload excessivo e consumo de memória.
- **Versionamento por caminho de URL (`/api/v1/`)** — explicita a versão de forma simples e legível em URLs, facilitando roteamento e testes na Browsable API; alternativa rejeitada: versionamento por cabeçalho `Accept` que dificulta a exploração manual no Swagger e navegador.
- **Impacto de queries na listagem de 20 encomendas**: sem `prefetch_related` ocorrem **22 queries** (1 contagem + 1 encomendas + 20 queries N+1 de itens); com `prefetch_related(Prefetch("items", ...))` o endpoint corre em apenas **3 queries**.


## Ficha 03 — autenticação, autorização e segurança · auth, authz and security

- **Tempos de vida dos tokens: access 30 min, refresh 1 dia, com rotação + blacklist** — um access roubado expira depressa; cada refresh usado é posto na blacklist, por isso reutilizá-lo dá `401 Token is blacklisted` e denuncia o roubo; alternativa rejeitada: access de horas/dias sem rotação.
- **A SPA guarda os tokens em memória (store Pinia), não em `localStorage`** — qualquer XSS lê o `localStorage`; em memória o token morre com o separador e o custo é um novo login ao recarregar (aceitável com refresh de 1 dia). Alternativa adiada: refresh num cookie `HttpOnly` + `SameSite=Strict` (o JS não o lê), que exige uma vista própria a pôr o cookie e proteção CSRF no endpoint de refresh.
- **`DEFAULT_PERMISSION_CLASSES = [IsAuthenticated]`** — a API está fechada por omissão; cada vista que abre (`CategoryViewSet` `AllowAny`, leituras de `ProductViewSet`) di-lo num comentário; alternativa rejeitada: aberto por omissão e fechar vista a vista (esquecer uma = fuga).
- **Papel = pertença ao grupo `gestores`, criado por migração de dados** (`shop/migrations/0002_create_gestores_group.py`) — existe em dev, CI e prod sem passos manuais; o `User` continua vazio; alternativa rejeitada: campo `is_manager` no `User`.
- **Catálogo (produtos e categorias) legível por anónimos** — é a montra da loja; só a escrita de produtos exige gestor (`IsGestorOrReadOnly`).
- **`/customers/`, `/payments/`, `/order-items/` só para gestores** — expõem dados de todos os clientes; um cliente cria linhas pela criação aninhada de `/orders/` e paga por `/orders/{id}/pay/`.
- **Encomenda alheia = 404, com duas camadas** — `get_queryset()` filtra por `customer__user=request.user` (gestores veem tudo) e `IsOwnerOrGestor.has_object_permission` volta a verificar em retrieve/update/destroy/`pay`; `perform_create` tira o `customer` do token, e `customer`/`status`/`total` são `read_only_fields`.
- **Throttle `auth` 10/minute só no login**, Argon2 como hasher principal (PBKDF2 em segundo para migrar hashes antigos), `min_length` 12, CORS só para `CORS_ALLOWED_ORIGINS` (`.env`, por omissão `http://localhost:5173`) e apenas em `/api/`.
- **`check --deploy` limpo em `config.settings.prod`** — acrescentado `SECURE_HSTS_PRELOAD`, `SECURE_CONTENT_TYPE_NOSNIFF`, `SECURE_REFERRER_POLICY`; `SECRET_KEY` vem do ambiente sem valor por omissão. Com `SECRET_KEY=x` (o valor do enunciado) o Django avisa `security.W009` — e bem, a chave é curta; com uma chave real (`python -c "import secrets; print(secrets.token_urlsafe(64))"`) dá `no issues (0 silenced)`.
- **Teste de N+1 da Ficha 02 passou de ≤ 3 para ≤ 4 queries** — a query extra é o `is_gestor()` (pertença ao grupo) no `get_queryset`; continua constante, sem N+1.

### Matriz endpoint × papel

| Endpoint | anónimo | cliente | gestor |
|---|---|---|---|
| `POST /api/v1/auth/token/` | 200 (credenciais válidas) · 401 · 429 à 11.ª/min | igual | igual |
| `POST /api/v1/auth/token/refresh/` | 200 · 401 se reutilizado (blacklist) | igual | igual |
| `GET /api/v1/me/` | 401 | 200 | 200 (`groups: ["gestores"]`) |
| `GET /api/v1/categories/` (lista e detalhe) | 200 | 200 | 200 |
| `GET /api/v1/products/` (lista e detalhe) | 200 | 200 | 200 |
| `POST /api/v1/products/` | 401 | 403 | 201 |
| `PATCH/PUT/DELETE /api/v1/products/{id}/` | 401 | 403 | 200 / 200 / 204 |
| `GET /api/v1/orders/` | 401 | 200, só as suas | 200, todas |
| `POST /api/v1/orders/` | 401 | 201 (`customer` = ele próprio) | 201 |
| `GET/PATCH/DELETE /api/v1/orders/{id}/` — própria | 401 | 200 / 200 (`status` ignorado) / 204 | 200 / 200 / 204 |
| `GET/PATCH/DELETE /api/v1/orders/{id}/` — alheia | 401 | 404 | 200 / 200 / 204 |
| `POST /api/v1/orders/{id}/pay/` — própria | 401 | 200 (409 se não `pending`) | 200 |
| `POST /api/v1/orders/{id}/pay/` — alheia | 401 | 404 | 200 |
| `/api/v1/customers/`, `/payments/`, `/order-items/` | 401 | 403 | 200 / 201 |

### Sem o filtro do `get_queryset`

Com `orders.filter(customer__user=self.request.user)` comentado falham 5 testes: `test_list_orders_by_role[customer-own]` (o cliente passa a ver as encomendas de todos) e `test_other_customers_order_is_404[get|patch|delete|post-pay/]`. Nestes 4 a resposta passa a **403**, não 200: a segunda camada (`IsOwnerOrGestor`) ainda trava o acesso, mas confirma que a encomenda existe. Só a lista vaza dados de facto — é por isso que são precisas as duas camadas.
