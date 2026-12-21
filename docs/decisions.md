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


## Ficha 03 — Parte 1: autenticação · authentication

- **JWT (Bearer) para `/api/v1/`, sessões só para `/admin/` e para a Browsable API** — a SPA Vue (Aulas 05–06) corre noutra origem (`localhost:5173`) e um cliente mobile ou outro serviço deve reutilizar o mesmo login; com Bearer nada viaja sozinho, logo não há CSRF na API. Escolha por cliente: o back office por sessão (`SessionAuthentication` em segundo lugar), a SPA por JWT. Alternativa rejeitada para a SPA: sessão + cookie, que obrigaria a API e a SPA no mesmo site ou a `CORS_ALLOW_CREDENTIALS` e à dança do token CSRF.
- **Tempos de vida: access 30 min, refresh 1 dia, `ROTATE_REFRESH_TOKENS` + `BLACKLIST_AFTER_ROTATION`** — o `exp` é a única revogação gratuita, por isso o access é curto; cada refresh usado vai para a blacklist e reutilizá-lo dá `401 Token is blacklisted`, o que denuncia um refresh roubado. Alternativa rejeitada: access de horas/dias sem rotação.
- **Onde a SPA guarda os tokens: access só em memória (store Pinia), refresh no `localStorage`** — tokens no corpo da resposta, a SPA envia ela própria `Authorization: Bearer …`, sem CSRF. O access em memória desaparece com o separador; o refresh no `localStorage` permite recarregar a página sem novo login, e o risco de XSS fica limitado pela vida curta + rotação com blacklist (e, mais tarde, por uma CSP `script-src 'self'`). **Porque não a cookie `HttpOnly`:** é ilegível para o XSS, mas volta a viajar sozinha — o CSRF regressa (SameSite + token CSRF), exige API e SPA no mesmo site ou `CORS_ALLOW_CREDENTIALS` com flags de cookie cuidadosas, e uma vista própria para pôr e rodar a cookie; para o M1 o custo não compensa.
- **`DEFAULT_PERMISSION_CLASSES = [IsAuthenticated]`** — a API não confia em ninguém por omissão; cada vista que abre di-lo num comentário (`CategoryViewSet` `AllowAny`, leituras de `ProductViewSet`). Alternativa rejeitada: aberto por omissão e fechar vista a vista (esquecer uma = fuga).

## Ficha 03 — Parte 2: autorização · authorization

- **Papel = pertença ao grupo `gestores`, criado por migração de dados** (`shop/migrations/0002_create_gestores_group.py`) — existe em dev, CI e prod sem passos manuais e atribui-se no admin sem deploy; o `User` continua vazio e `is_staff`/`is_superuser` ficam só para o admin. O resultado de `is_gestor()` fica guardado no objeto do utilizador: uma query ao grupo por pedido, não uma por chamada. Alternativa rejeitada: campo `is_manager` no `User`.
- **Catálogo (produtos e categorias) legível por anónimos** — é a montra da loja (matriz do slide 17); só a escrita de produtos exige gestor (`IsGestorOrReadOnly`).
- **Encomendas com duas camadas, ambas obrigatórias** — `get_queryset()` filtra por `customer__user=request.user` (gestores veem tudo), por isso as listas só mostram as suas e uma encomenda alheia é **404** (não se revela que existe); `IsOwnerOrGestor.has_object_permission` volta a verificar em retrieve/update/destroy e em `pay`. `perform_create` tira o `customer` do token, nunca do corpo.
- **Mass assignment: `customer`, `status`, `total` em `read_only_fields`** de `OrderSerializer`; `unit_price` e totais calculados no servidor (o dinheiro nunca vem do cliente). Um papel decide o resto: `get_serializer_class()` devolve `GestorOrderSerializer` (status escrevível, ex. `shipped`) a gestores; o cliente só muda o estado pela ação `pay` (`services.py`, 409 em estado errado).
- **Apagar uma encomenda só enquanto está `pending`** (`services.delete_order`, com `select_for_update`) — devolve as quantidades ao stock e apaga o pagamento pendente que o seed cria; `paid`/`shipped` são histórico financeiro → 409. Antes, o `PROTECT` de `Payment.order` dava 500 em qualquer encomenda do seed. Do mesmo modo, `items` só se definem na criação (`PATCH` com `items` → 400) e um produto repetido nos itens → 400, em vez do 500 da `UniqueConstraint(order, product)`.
- **`slug` e `sku` gerados pelo servidor quando omitidos** no `POST /products/` — o corpo do enunciado (`name`, `price`, `stock`, `category`) dá 201 a um gestor.
- **`/customers/`, `/payments/`, `/order-items/` só para gestores** (`IsGestor`) — expõem dados de todos os clientes; um cliente cria linhas pela criação aninhada de `/orders/` e paga por `/orders/{id}/pay/`.

### Matriz endpoint × papel

`shop/tests/test_auth.py` testa esta tabela linha a linha, pela mesma ordem (comentários `# 1.` … `# 9.`).

| # | Endpoint | anónimo | cliente | gestor | Classe / mecanismo |
|---|---|---|---|---|---|
| 1 | `GET /categories/`, `/products/` (lista e detalhe) | 200 | 200 | 200 | `AllowAny` / `IsGestorOrReadOnly` (leitura pública) |
| 2 | `POST` / `PATCH` / `DELETE /products/` | 401 | 403 | 201 / 200 / 204 | `IsGestorOrReadOnly` |
| 3 | `GET /orders/` | 401 | 200, só as suas | 200, todas | filtro do `get_queryset` |
| 4 | `GET /orders/{id}/` (de outro) | 401 | 404 (também `PATCH`, `DELETE`, `pay`) | 200 | filtro → 404 |
| 5 | `POST /orders/` | 401 | 201, dono = eu | 201, dono = eu | `perform_create` + `customer` só de leitura |
| 6 | `PATCH /orders/{id}/` (própria) | 401 | 200, sem mudar o `status` | 200, muda o `status` | `IsOwnerOrGestor` + `read_only_fields` / `GestorOrderSerializer` |
| 6b | `DELETE /orders/{id}/` (própria) | 401 | 204 se `pending`, 409 nos outros estados | igual | `IsOwnerOrGestor` + `services.delete_order` |
| 7 | `POST /orders/{id}/pay/` (própria) | 401 | 200 (409 se não `pending`) | 200 | `has_object_permission` na ação |
| 8 | `GET /customers/`, `/payments/`, `/order-items/` | 401 | 403 | 200 | `IsGestor` |
| 9 | `GET /me/` | 401 | 200 | 200 | `IsAuthenticated` |
| 10 | `GET /reviews/`, `/reviews/{id}/` | 200 | 200 | 200 | `AllowAny` / `IsReviewOwnerOrGestorOrReadOnly` (montra pública) |
| 11 | `POST /reviews/` | 401 | 201 (se comprou o produto) | 201 (se comprou o produto) | `IsReviewOwnerOrGestorOrReadOnly` + compra verificada |
| 12 | `PATCH` / `DELETE /reviews/{id}/` | 401 | 200 / 204 (própria), 403 (alheia) | 200 / 204 (qualquer) | `IsReviewOwnerOrGestorOrReadOnly` (moderação/dono) |
| 13 | `GET`, `POST`, `PATCH`, `DELETE /coupons/` | 401 | 403 | 200 / 201 / 204 | `IsGestor` (gestão interna de promoções) |
| 14 | `POST /coupons/validate/` | 401 | 200 (se válido), 400 (se inválido) | 200 / 400 | `IsAuthenticated` + `validate_coupon_code` |
| — | `POST /auth/token/` | 200 com credenciais válidas · 401 · 429 à 11.ª/min | igual | igual | `ScopedRateThrottle` (`auth`) |
| — | `POST /auth/token/refresh/` | 200 · 401 se reutilizado | igual | igual | rotação + blacklist |

### Sem o filtro do `get_queryset`

Com `orders.filter(customer__user=self.request.user)` comentado falham 6 testes: `test_list_orders_by_role[customer-own]` (o cliente passa a ver as encomendas de todos — a lista vaza dados), `test_get_other_customers_order_by_role[customer-404]` e `test_other_customers_order_is_404_for_every_method[get|patch|delete|post-pay/]`. Nestes 5 a resposta passa a **403**, não 200: a segunda camada (`IsOwnerOrGestor`) ainda trava o acesso, mas confirma que a encomenda existe (IDOR por enumeração). Esquecer a primeira camada vaza a lista; esquecer a segunda deixa passar um `PATCH` forjado num id conhecido — por isso as duas.

## Ficha 03 — Parte 3: hardening

- **CORS só para `CORS_ALLOWED_ORIGINS`** (do `.env`, por omissão `http://localhost:5173`) e só em `^/api/.*$` (o admin fica de fora); `CorsMiddleware` em primeiro para o preflight `OPTIONS` (que não traz `Authorization`) nunca levar 401. Sem `CORS_ALLOW_CREDENTIALS` — não usamos cookies. Nunca `CORS_ALLOW_ALL_ORIGINS` fora de dev.
- **Throttling** — `anon` 100/hour e `user` 1000/hour em toda a API, `auth` 10/minute só no login (`ThrottledTokenObtainPairView`): a 11.ª tentativa num minuto dá 429 com `Retry-After`. Throttling em vez de bloquear a conta (bloquear é um DoS contra os nossos próprios utilizadores). Atrás do Nginx (Aula 08) é preciso definir `NUM_PROXIES`, senão toda a gente partilha o IP do proxy.
- **Passwords: Argon2 primeiro, PBKDF2 segundo** (os hashes antigos continuam válidos e são migrados no próximo login); `MinimumLengthValidator` com `min_length` 12. O `test.py` mantém o `MD5PasswordHasher` de propósito — os testes não medem hashing.
- **Segredos** — `SECRET_KEY` vem do ambiente sem valor por omissão; `SECRET_KEY_FALLBACKS` (do `.env`) permite rodá-la sem fazer logout a toda a gente (assina sessões, CSRF, reposição de password e agora os JWT).
- **`check --deploy` limpo em `config.settings.prod`** — acrescentados `SECURE_HSTS_PRELOAD`, `SECURE_CONTENT_TYPE_NOSNIFF`, `SECURE_REFERRER_POLICY`. Com `SECRET_KEY=x` (o valor do enunciado) o Django avisa `security.W009` — e bem, a chave é curta; com uma chave real (gerada com `get_random_secret_key()`) dá `System check identified no issues (0 silenced)`.
- **Injeção (A03)** — nenhum `raw()`, `RawSQL`, `extra()`, `mark_safe` ou `|safe` no código; tudo passa pelo ORM, que parametriza.
- **O teste de N+1 da Ficha 02 passou de ≤ 3 para ≤ 4 queries** — a query extra é o `is_gestor()` (pertença ao grupo), uma por pedido; continua constante, sem N+1.

## Milestone 1 (M1) — Recursos de Domínio por Membro

- **Recurso de Membro 1: `Review` (Avaliações de Produtos)**:
  - **Leitura pública (`AllowAny`)**: as avaliações e classificações fazem parte da montra e catálogo da loja; qualquer utilizador (mesmo anónimo) pode ler as reviews de produtos.
  - **Regra de compra verificada (`customer_has_purchased_product`)**: um cliente só pode avaliar produtos que constem em encomendas suas com estado `paid` ou `shipped`, prevenindo spam e falsas avaliações na plataforma.
  - **Unicidade por cliente e produto**: garantida na base de dados por `UniqueConstraint(fields=["product", "customer"])` e no serializer em `validate()`.
  - **Permissões por objeto**: autor da avaliação pode atualizar e remover a sua avaliação; gestores do grupo `gestores` têm privilégios de moderação e podem apagar avaliações abusivas; clientes terceiros recebem `403 Forbidden`.
  - **Prevenção de N+1**: consulta otimizada no `ReviewViewSet.get_queryset()` com `select_related("product", "customer__user")`.

- **Recurso de Membro 2: `Coupon` (Cupões de Desconto)**:
  - **Gestão restrita a gestores (`IsGestor`)**: a listagem, criação, edição e remoção de cupões (`/api/v1/coupons/`) é exclusiva de gestores da loja. Clientes e anónimos não têm acesso de leitura ou escrita ao inventário de cupões (`403` / `401`).
  - **Validação atómica de cupões (`/api/v1/coupons/validate/`)**: ação customizada com permissão `IsAuthenticated` que permite a qualquer cliente submeter um código para verificar elegibilidade, percentagem de desconto e validade temporal, sem enumerar outros cupões.
  - **Normalização e integridade**: código do cupão normalizado para maiúsculas (`UPPERCASE`); `CheckConstraint` garantem percentagem entre 1 e 100%, `times_used <= max_uses` e data limite posterior à data de início (`valid_to > valid_from`).

## Ficha 03 — Parte 5: Opcionais de Segurança (Muito Bom)

- **Content Security Policy (CSP - Opção 1)**: implementado `ContentSecurityPolicyMiddleware` que injeta o cabeçalho `Content-Security-Policy: default-src 'self'; script-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net; style-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net; img-src 'self' data: https:; font-src 'self' data: https://cdn.jsdelivr.net; object-src 'none'; frame-ancestors 'none';` em todas as respostas HTTP; mitiga vetores de XSS e injeção de scripts maliciosos garantindo compatibilidade estrita com a documentação OpenAPI / Swagger UI; alternativa rejeitada: confiar apenas na sanitização de dados no cliente sem defesa em profundidade por cabeçalhos.
- **Audit Log de Operações Críticas (Opção 2)**: modelo imutável `AuditLog` na app `core` com registo atómico através de `log_audit()`; audita transições financeiras (`order.paid`), eliminações com devolução de stock (`order.deleted`), validações de cupões (`coupon.validated`) e ciclo de vida de avaliações (`review.created`, `review.deleted`); consulta do histórico exposta no endpoint `/api/v1/audit-logs/` com permissão exclusiva `IsGestor`.

## Ficha 04 — SPA Vue autenticada · Authenticated Vue SPA

- **`frontend/` no mesmo repositório (monorepo)** — simplifica a sincronização de tipos estritos com o OpenAPI da API, testes unificados e gestão de commits para equipa pequena; alternativa rejeitada: repositórios separados (polyrepo), com complexidade acrescida de versionamento e sincronização de schemas.
- **CORS em desenvolvimento e em produção (com `django-cors-headers`)** — a API valida e responde diretamente à origem do cliente (`http://localhost:5173` em dev) refletindo o comportamento real de origens cruzadas em produção; alternativa rejeitada: proxy no Vite (`server.proxy`), que esconde erros de CORS em desenvolvimento e falha se a SPA for servida de um CDN/origem distinta em produção.
- **URL como fonte de verdade para o estado da lista (`route.query` com `?search=...&page=...`)** — viabiliza partilha de links diretos, bookmarking e navegação nativa do histórico (Voltar/Avançar do browser); alternativa rejeitada: filtros e página apenas em memória no Pinia ou `ref` local, que se perdem no reload da página.
- **Access token apenas em memória e refresh token no `localStorage` com rotação e blacklist** — o access token é volátil na store Pinia evitando exposição persistente; o refresh token no `localStorage` suporta sessões persistentes via rotação atómica e blacklist automática no 401; alternativa rejeitada: guardar access token no `localStorage` (suscetível a exfiltração XSS) ou cookies `HttpOnly` com proteção CSRF em domínios cruzados.
- **Tipos TypeScript gerados automaticamente a partir do OpenAPI (`openapi-typescript`)** — assegura fidelidade estrita ao contrato gerado pelo backend (`src/api/schema.d.ts`), capturando divergências de contrato em tempo de build (`vue-tsc --build`); alternativa rejeitada: tipos declarados manualmente, vulneráveis a desfasamento silencioso e erros de digitação.
- **Navigation Guard global (`router.beforeEach`) com `meta.requiresAuth` e sincronização assíncrona (`auth.init()`)** — protege todas as rotas privadas no cliente antes da renderização e preserva o destino no parâmetro `?next=`; no arranque/F5 aguarda pela reposição da sessão a partir do refresh token para evitar redirecionamentos espúrios para o login; alternativa rejeitada: guards dispersos em componentes ou verificação reativa pós-montagem com flash de conteúdo restrito.
- **Erros de validação da API projetados diretamente ao lado do campo correspondente (`errors[field]`)** — converte os erros 400 do Problem Details / DRF em feedback visual contextualizado junto ao respetivo input com `aria-invalid` e `aria-describedby` acessíveis; alternativa rejeitada: alerta genérico apenas no topo do ecrã ou diálogos modais bloqueantes.
- **Padrão estrito de quatro estados em todos os ecrãs assíncronos (`loading`, `error`, `empty`, `data`)** — garante previsibilidade de UX com esqueletos visuais (skeletons) no carregamento, recuperação graciosa com botão de retry em caso de falha da API, ecrãs vazios orientados à ação quando não existem registos, e renderização reativa dos dados; alternativa rejeitada: ecrã em branco durante o fetch ou tabelas vazias sem explicação.
- **Filtro dinâmico de categorias (`CategoryChips.vue`, antes `CategoryFilter.vue`) e pesquisa com `useDebounce` (Parte 3 — Opcional)** — pesquisa em tempo real com debounce de 300ms atualiza o URL sem bloquear o utilizador com `v-model.lazy`, e as chips consomem `/api/v1/categories/` (com contagem de produtos por categoria) sincronizando `?category=` na query string; no redesign o `<select>` original foi substituído por chips e removido, com os testes migrados para `CategoryChips.spec.ts`; alternativa rejeitada: `v-model.lazy` com necessidade de blur/Enter para pesquisar e filtragem estática apenas no cliente sem persistência no URL.
- **Cliente HTTP: `get`/`post` próprios nas vistas, `createClient<paths>` do `openapi-fetch` ao lado** — as vistas usam o cliente da Aula 05 tipado com os aliases gerados (`type Product = components['schemas']['Product']`); o `api` do `openapi-fetch` prova o contrato em compilação (`query: { foo: 1 }` não compila). Alternativa rejeitada: migrar todas as vistas a meio da ficha, sem ganho de tipos.
- **O ciclo 401 → renovar → repetir vive num só sítio: `sendWithAuth()` em `api/client.ts`** (feedback da Ficha 04) — `get`, `post` e o `fetch` do `openapi-fetch` só dizem como enviar uma tentativa com um token; o Bearer, a renovação única e a decisão de repetir estão numa função, e `skipAuthRefresh` é a única exceção (refresh e logout). O `apiClientAuth.spec.ts` corre os mesmos 4 cenários contra os três caminhos (repete com o novo token e o mesmo corpo; renovação falhada devolve o 401; nunca renova duas vezes; sem sessão não há `Authorization`). Alternativa rejeitada: a lógica copiada em três sítios (antes), onde uma correção num deles não chegava aos outros — foi assim que o retry do `openapi-fetch` chegou a reutilizar um corpo de POST já lido.
- **Erros de `items[i].quantity` mapeados por posição para o produto enviado** — a API vê uma linha por produto e o saco uma por tamanho, por isso o erro fica guardado por `product.id` e aparece em todas as linhas desse produto; o `invalid_params` do RFC 9457 achata o mesmo erro para `items[1].quantity`. Alternativa rejeitada: só uma mensagem no topo.
- **Renovação recusada → `/login?next=` através de um callback registado pelo router** (`onSessionExpired` em `stores/auth.ts`) — a store não importa o router (o router já importa a store), e um 429 ou falha de rede não termina a sessão. Alternativa rejeitada: um `watch(isLoggedIn)` global, que também disparava no logout manual.
- **`OrderStatusBadge` com `Record<OrderStatus, string>` em vez de um `switch` no template** — tem a mesma garantia do `switch` sem `default` (um estado novo na union sem texto não compila) e é a única tabela de rótulos.

## Ficha 05 — tarefas, tempo real · tasks, real time (Partes 1 e 2)

- **O recibo é idempotente pela marca `Payment.receipt_sent_at`** — `send_order_receipt(order_id)` recebe o id, tranca o pagamento com `select_for_update`, sai com `already-sent` se a marca já existe, e envia o email e grava a marca na mesma transação; como `CELERY_TASK_ACKS_LATE = True` e o broker entrega pelo menos uma vez, uma segunda entrega (ou um retry) não manda um segundo email. Alternativa rejeitada: confiar que o Celery entrega uma só vez (não garante) ou marcar só num registo do Redis, que não se tranca na mesma transação que o pagamento.
- **`transaction.on_commit(lambda: send_order_receipt.delay(order_id))` dentro do `pay_order`** — a mensagem só chega ao broker depois do COMMIT: um `.delay()` dentro do `atomic()` podia ser lido pelo worker antes do commit (pagamento ainda `pending`, a tarefa saía com `no-payment`) ou ficar na fila de um pagamento revertido. O `pay` continua síncrono e responde logo; se o worker estiver parado, a mensagem espera no Redis. Alternativa rejeitada: `.delay()` direto ou enviar o email dentro do pedido HTTP.
- **Relatório `POST /reports/orders/` → 202 com `status_url`; o dono da tarefa fica na cache (`task:<id>:owner`, Redis /1, 1 h) e uma tarefa alheia ou desconhecida dá 404** — o backend de resultados do Celery não sabe quem pediu a tarefa, por isso o dono é gravado antes de enfileirar (id gerado com `celery.uuid()`), e o 404 segue a regra das encomendas da Ficha 03: não dizemos que a tarefa existe. O gestor lê qualquer uma. Alternativa rejeitada: 403 (confirma que o id existe) ou um modelo `Report` na base de dados, que para um estado de 1 h é uma migração e uma limpeza a mais.
- **Comandos para correr:** `docker compose up -d` (PostgreSQL + Redis) · `uv run python manage.py runserver` (API) · `uv run celery -A config worker -l info --pool=solo` (worker; `--pool=solo` porque o pool por omissão não funciona no Windows). Nos testes e no CI não há Redis: `config/settings/test.py` põe o Celery em modo eager com resultados e cache em memória.

## Milestone 2 (M2) — Melhorias de Arquitetura e Domínio (Feedback M1)

- **Erros formatados estritamente em RFC 9457 (`problem_details_exception_handler`)** — respostas de erro da API utilizam `application/problem+json` com campos padronizados (`type`, `title`, `status`, `detail`, `instance`, `invalid_params`), preservando retrocompatibilidade com validação por campo; alternativa rejeitada: formato não padronizado nativo do DRF.
- **Endpoint dedicado de Logout com revogação e blacklist atómica (`POST /api/v1/auth/logout/`)** — invalida ativamente o refresh token no servidor através do `token_blacklist` do SimpleJWT, impedindo reutilização de sessão; alternativa rejeitada: logout apenas no cliente (deixar o token ativo até expirar).
- **Sequências de ID no seed sem chaves primárias fixas e sincronização PostgreSQL** — encomendas geradas pelo `seed.py` deixam a sequência autoincrement de `Order` fluir naturalmente, prevenindo colisões de integridade em `POST /orders/`; alternativa rejeitada: IDs hardcoded (`id=i`).
- **Ciclo de vida do Cupão com consumo real, regra de unicidade por cliente e regra por objeto** — cupão associado a `Order.coupon`, desconto refletido no pagamento, `times_used` incrementado atomicamente (`F("times_used") + 1`), validação "uma vez por cliente" e regra de autorização por objeto em `GET /coupons/{id}/`; alternativa rejeitada: cupão isolado sem consumo e sem aplicação financeira.
- **Imagens de produto: original + duas derivadas WebP geradas no servidor (`image`, `image_webp` 1200 px, `image_thumb` 400 px) num service (`shop/media.py`), não em `Product.save()`** — a grelha descarrega só a miniatura de 400 px, o detalhe a de 1200 px, e o original fica como fallback do `<img>` para browsers sem WebP; o upload é uma ação própria (`POST /products/{id}/image/`, gestores) e as URLs são só de leitura no serializer; alternativa rejeitada: um único campo WebP e redimensionamento no browser (descarrega 1200 px na grelha) ou conversão dentro de `save()` (reprocessa a cada gravação e mistura I/O de ficheiros com o modelo).

### M2 — Contentores e produção local (ponto 8)

- **Nginx serve a SPA e encaminha `/api/` e `/admin/` para o Gunicorn: uma só origem em produção** — a SPA é construída com `VITE_API_URL=""` e `resolveApiUrl()` usa a origem da página; sem CORS nem preflight `OPTIONS` em produção (o CORS fica só para o Vite em desenvolvimento). Alternativa rejeitada: SPA e API em portas diferentes com CORS também em produção.
- **`try_files $uri $uri/ /index.html`** — com `createWebHistory`, um F5 em `/orders` chega ao Nginx como pedido de ficheiro; sem o fallback dava 404 em vez de deixar o Vue Router decidir.
- **Imagem do backend multi-stage (uv → `python:3.13-slim`), Gunicorn, utilizador sem privilégios** — o builder instala só as dependências de produção (`--no-dev`) a partir do `uv.lock`; o runtime não tem uv nem compiladores. Alternativa rejeitada: `runserver` dentro do contentor.
- **`migrate` + `collectstatic` no arranque do backend, `seed` manual** — os dois primeiros são idempotentes e fazem parte de arrancar; o seed é um passo explícito de demonstração. O worker do Celery usa a mesma imagem sem o entrypoint, para não correr dois `migrate` em paralelo.
- **Estáticos do admin e imagens de produto em volumes partilhados, servidos pelo Nginx** — o Django com `DEBUG=False` não serve ficheiros. Alternativa rejeitada: WhiteNoise (mais uma dependência para o que o Nginx já faz).
- **HTTPS por variável, seguro por omissão (`HTTPS_ENABLED`, default `True`)** — liga redirect, cookies `Secure` e HSTS; o `.env.example` desliga-o porque o M2 corre em `http://localhost`, e o `check --deploy` do CI corre com o valor por omissão. Alternativa rejeitada: desligar as definições no próprio `prod.py`.
- **Email por variável (`EMAIL_BACKEND`, SMTP por omissão)** — sem servidor de email no M2, o `.env.example` escolhe a consola e o recibo aparece nos logs do worker.
- **Job de CI `Docker (compose.prod)`** — repete em cada push o que o README pede num clone limpo (sobe a stack, seed, e testa API, SPA, `try_files` e estáticos através do Nginx), para o ponto 8 não depender de alguém se lembrar de testar à mão.

### M2 — Ecrã de gestão de cupões (pontos 2, 6 e 9 · recurso Coupon)

- **`/gestao/cupoes` na SPA, só para o grupo `gestores` (`meta.role`), em vez do admin do Django** — o ponto 6 pede os dois papéis *na SPA* e o ponto 9 um ecrã com Vitest, quatro estados e erros por campo; o admin não passa pela API nem pelo `IsGestor`, e obrigaria a dar `is_staff` ao gestor. A interface esconde (guard + link só no menu do gestor); a API recusa na mesma ao cliente (`403`).
- **O ecrã usa só o cliente tipado (`api.GET/POST/PATCH`) e tipos gerados (`Coupon`, `CouponRequest`, `PaginatedCouponList`)** — nenhum tipo do recurso escrito à mão; mudar um campo do `CouponSerializer` parte o `type-check`.
- **`COMPONENT_SPLIT_REQUEST: True` no drf-spectacular** — sem tipos de pedido separados, o corpo do `POST` exigia campos só de leitura (`id`, `times_used`, `created_at`) e o cliente tipado não compilava. Alternativa rejeitada: um tipo de pedido escrito à mão na SPA.
- **Ação própria do recurso: ativar/desativar; sem editar código nem percentagem** — um cupão emitido não muda de código nem de desconto (a API devolve 400); a interface não oferece essa edição.
- **O estado de um cupão inválido diz porquê (Agendado / Esgotado / Expirado)** — a validade é decidida pelo servidor (`is_valid`); a SPA só usa as datas e utilizações da mesma resposta para explicar.
- **Unicidade do código sem distinguir maiúsculas (correção ao M1)** — o código é guardado em maiúsculas depois do `UniqueValidator` do modelo; `"promo20"` passava a validação e a BD respondia 500 contra `PROMO20`.
- **Cupão em destaque único na barra da loja (`Coupon.is_featured`, migração `0009`)** — `UniqueConstraint` parcial (`condition=Q(is_featured=True)`) garante no máximo 1 cupão em destaque; `GET /api/v1/coupons/featured/` (`AllowAny`) expõe apenas `{code, discount_percent}` se estiver válido (ou `204`), substituindo o `BEMVINDO10` hardcoded em `App.vue`.
- **Permissões `shop.*` no grupo `gestores` (seed)** — o `gestor` mantém `is_superuser=False` (menor privilégio), mas passa a poder gerir os modelos da loja no `/admin/` (categorias, produtos, encomendas, cupões).
- **Filtro JSONB em `Product.attributes` com índice GIN (`shop_prod_attrs_gin_idx`, migração `0010`)** — `GET /api/v1/products/?attr=Cor:Preto` (repetível) traduz para `attributes__contains={...}` (`@>`) e `?has_attr=Material` traduz para `attributes__has_key` (`?`). Escolhemos `GinIndex(fields=["attributes"])` com a classe por omissão `jsonb_ops` em vez de `jsonb_path_ops`, porque `jsonb_ops` acelera ambos os operadores (`@>` e `?`), enquanto `jsonb_path_ops` só acelera `@>`; `attributes__<k>__icontains` foi evitado porque força `Seq Scan` e não usa o índice GIN. Verificado com `EXPLAIN (FORMAT JSON)` no PostgreSQL.

### M2 — Ecrã "As minhas avaliações" (pontos 2, 6 e 9 · recurso Review)

- **Filtro `?mine=true` em `ReviewFilter` em vez de `?customer=<id>`** — a SPA só conhece o `id` do `User` (vindo do `/api/v1/me/`), não o `id` interno do `Customer`. O parâmetro `mine` resolve a ligação `user→customer` no servidor sem expor IDs internos do modelo `Customer` nem obrigar a SPA a fazer dois pedidos (me + customer lookup). Alternativa rejeitada: `?customer=<id>`, que exigiria à SPA conhecer o id do `Customer` ou fazer uma query extra, e poderia permitir enumeração de reviews de outros clientes se o filtro não verificasse a autenticação.

### M2 — Só tipos gerados do OpenAPI (ponto 2)

- **`src/types.ts` só tem aliases de `components['schemas']`** — `OrderStatus` (`OrderStatusEnum`), `TokenPair` (`TokenObtainPair`), `TokenRefreshResponse`, `Problem`, `CouponValidation` e um `*Page` por recurso (`PaginatedProductList`…) em vez do `Paginated<T>` genérico. O `OrderTrackingStep` é da interface e passou para `utils/orderTracking.ts`. Alternativa rejeitada: tipos à mão "iguais" aos do schema, que deixam de ser iguais sem ninguém reparar.
- **O que a SPA usava e não estava no OpenAPI foi declarado na API, não na SPA** — a resposta de `POST /coupons/validate/` (`CouponValidateResponseSerializer`) e o envelope RFC 9457 (`APPEND_COMPONENTS` → `Problem`).
- **`Product.attributes` (JSONField, migração `0008`)** — a SPA tinha `Product & { attributes? }` escrito à mão e mostrava um `<dl>` que, na API real, nunca vinha: o modelo não tinha o campo. Agora é um `DictField` de texto (objeto simples; listas e objetos aninhados → 400) e o seed preenche-o.
- **CI: `npm run openapi:generate` + `git diff --exit-code src/api/schema.d.ts`** — com o diff do `schema.yaml` no job do backend, a cadeia serializer → `schema.yaml` → `schema.d.ts` → `type-check` fica verificada em cada push.

### M2 — A SPA do grupo (ponto 11: uma linha por decisão)

- **Cliente gerado** — `openapi-typescript` gera `src/api/schema.d.ts` a partir do `schema.yaml` (`npm run openapi:generate`); o `openapi-fetch` dá o cliente tipado e `src/types.ts` só tem aliases. Detalhe na secção "Só tipos gerados" acima.
- **Onde vive a sessão** — access só em memória (store Pinia `auth`), refresh no `localStorage`; F5 repõe a sessão com `auth.init()` antes do guard decidir. Alternativa rejeitada: cookie `HttpOnly` (ver Ficha 03).
- **Renovação do token** — um só sítio, `sendWithAuth()` em `api/client.ts`: num 401 renova uma vez, partilhada entre pedidos simultâneos, e repete; se falhar, `onSessionExpired` leva a `/login?next=`.
- **Guard** — `router.beforeEach` com `meta.requiresAuth` (sem sessão → `/login?next=`) e `meta.role: 'gestores'` (cliente → catálogo). Protege o ecrã; quem recusa os dados é sempre a API (401/403/404).
- **Erros** — a API responde RFC 9457 (`application/problem+json`, `invalid_params`, e cada campo com a sua lista); a SPA põe cada mensagem ao lado do seu campo (`aria-invalid`, `aria-describedby`) e mostra 409/429 como mensagem, não como ecrã de erro.
- **CORS ou proxy** — em desenvolvimento, CORS (`CORS_ALLOWED_ORIGINS` com o Vite); em produção não há nenhum dos dois: o Nginx serve a SPA e a API na mesma origem.
- **Nginx** — serve o `dist/` com `try_files` para o `index.html`, encaminha `/api/` e `/admin/` para o Gunicorn e serve `/static/` e `/media/`. Detalhe na secção "Contentores" acima.
- **Sem biblioteca de componentes** — CSS próprio com tokens (`src/assets/tokens.css`); a interface não precisava de mais e é menos código de terceiros para explicar.

### M2 — Menos código para defender

- **Sem GSAP nem Lenis; scroll e transições nativos** — o scroll suave (Lenis) e o GSAP só serviam a aparência, que o M2 não avalia, e obrigavam o `scrollBehavior` do router e o bloqueio de scroll dos modais a conhecer o Lenis. Saíram também o `ClothingRailHero.vue` (849 linhas que nenhuma página usava) e duas páginas HTML soltas na raiz. As transições de página e do saco continuam em CSS. O JS do build passou de 373 kB para 240 kB. Alternativa rejeitada: manter, e ter de explicar e alterar código de animação na defesa sem ganho na avaliação.

## M3 — O sistema em produção

- **Observabilidade mínima: Opção A (`django-prometheus` + logs JSON em `RequestLogMiddleware`)** — `/metrics` exposto apenas na rede interna de contentores (não encaminhado pelo Nginx), contador de negócio `shop_orders_paid_total{has_coupon}` incrementado exclusivamente em `transaction.on_commit(...)` e logs estruturados JSON sem PII (`LOG_JSON=true` em prod). Alternativa rejeitada: stack Prometheus/Grafana completa (`compose.obs.yaml`), que aumentava o código e a superfície de defesa sem ser obrigatória.
- **Exportação assíncrona visível na SPA (`OrdersView.vue`)** — liga `POST /api/v1/reports/orders/` (`202 Accepted`) e polling a `GET /api/v1/tasks/{task_id}/` com barra de progresso, resumo final, limpeza de timer em `onUnmounted` e `Retry` em falha; reutiliza os tipos gerados `TaskAccepted` e `TaskStatus` de `schema.d.ts`.
- **Otimizações de base de dados medidas com 50 037 encomendas (`seed_big`)** — índice `shop_order_created_desc_idx` + `select_related("customer__user", "coupon")` + `Subquery` correlacionada de `total` (Dário: −92,5% DB em `/orders/`) e índice composto `shop_order_status_created_idx` (Dinis: 418 → 0 linhas filtradas em `?status=pending`).
- **`python manage.py check --deploy --settings=config.settings.prod`** — corre no CI com `SECURE_SSL_REDIRECT=true` e `SECRET_KEY` forte; **zero avisos** em produção. Localmente (`compose.prod.yaml`), `HTTPS_ENABLED=False` desliga redirect/cookies `Secure`/HSTS apenas porque o ambiente de avaliação corre em `http://localhost` (o valor por omissão seguro continua `True`).
- **Valorização escolhida: testes E2E com Playwright no CI contra `compose.prod.yaml`** — o job `Docker (compose.prod)` corre 3 fluxos reais em Chromium atrás do Nginx (cliente: login → encomenda → pagamento → relatório assíncrono `202`; cliente bloqueado em `/gestao/cupoes`; gestor: gestão de cupões), sem adicionar código extra de produção para defender.
- **Trabalho de Investigação (ASGI vs. WSGI com LLM real)** — vive isolado no ramo `research/final` (`docs/artigo-ti.pdf`, 6 pág., `research/results/final_ac/`); a `main` do M3 apenas remete para o artigo, evitando duplicação.
- **Hardening pós-auditoria M3** — `PROMETHEUS_MULTIPROC_DIR` no `Dockerfile`/entrypoint (métricas consistentes entre os 3 workers Gunicorn), `LoggingJWTAuthentication` (`core/auth.py`) para propagar `user_id` aos logs JSON em pedidos Bearer JWT, `NUM_PROXIES=1` em `config/settings/prod.py`, bloqueio `select_for_update()` no `Coupon` em `pay_order` (`409` em vez de `500` sob concorrência), `get_queryset()` anti-IDOR em `CouponViewSet`, streaming `.iterator()` em `export_orders_report`, sanitização de `X-Request-ID` e `location = /metrics { return 404; }` + CSP no Nginx.
