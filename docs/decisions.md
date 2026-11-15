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
- **Cliente HTTP: `get`/`post` próprios nas vistas, `createClient<paths>` do `openapi-fetch` ao lado** — as vistas usam o cliente da Aula 05 tipado com os aliases gerados (`type Product = components['schemas']['Product']`); o `api` do `openapi-fetch` partilha o mesmo middleware (Bearer + uma renovação no 401, com uma cópia por ler do corpo para o retry) e prova o contrato em compilação (`query: { foo: 1 }` não compila). Alternativa rejeitada: migrar todas as vistas a meio da ficha, sem ganho de tipos.
- **Erros de `items[i].quantity` mapeados por posição para o produto enviado** — a API vê uma linha por produto e o saco uma por tamanho, por isso o erro fica guardado por `product.id` e aparece em todas as linhas desse produto; o `invalid_params` do RFC 9457 achata o mesmo erro para `items[1].quantity`. Alternativa rejeitada: só uma mensagem no topo.
- **Renovação recusada → `/login?next=` através de um callback registado pelo router** (`onSessionExpired` em `stores/auth.ts`) — a store não importa o router (o router já importa a store), e um 429 ou falha de rede não termina a sessão. Alternativa rejeitada: um `watch(isLoggedIn)` global, que também disparava no logout manual.
- **`OrderStatusBadge` com `Record<OrderStatus, string>` em vez de um `switch` no template** — tem a mesma garantia do `switch` sem `default` (um estado novo na union sem texto não compila) e é a única tabela de rótulos.

## Milestone 2 (M2) — Melhorias de Arquitetura e Domínio (Feedback M1)

- **Erros formatados estritamente em RFC 9457 (`problem_details_exception_handler`)** — respostas de erro da API utilizam `application/problem+json` com campos padronizados (`type`, `title`, `status`, `detail`, `instance`, `invalid_params`), preservando retrocompatibilidade com validação por campo; alternativa rejeitada: formato não padronizado nativo do DRF.
- **Endpoint dedicado de Logout com revogação e blacklist atómica (`POST /api/v1/auth/logout/`)** — invalida ativamente o refresh token no servidor através do `token_blacklist` do SimpleJWT, impedindo reutilização de sessão; alternativa rejeitada: logout apenas no cliente (deixar o token ativo até expirar).
- **Sequências de ID no seed sem chaves primárias fixas e sincronização PostgreSQL** — encomendas geradas pelo `seed.py` deixam a sequência autoincrement de `Order` fluir naturalmente, prevenindo colisões de integridade em `POST /orders/`; alternativa rejeitada: IDs hardcoded (`id=i`).
- **Ciclo de vida do Cupão com consumo real, regra de unicidade por cliente e regra por objeto** — cupão associado a `Order.coupon`, desconto refletido no pagamento, `times_used` incrementado atomicamente (`F("times_used") + 1`), validação "uma vez por cliente" e regra de autorização por objeto em `GET /coupons/{id}/`; alternativa rejeitada: cupão isolado sem consumo e sem aplicação financeira.
- **Imagens de produto: original + duas derivadas WebP geradas no servidor (`image`, `image_webp` 1200 px, `image_thumb` 400 px) num service (`shop/media.py`), não em `Product.save()`** — a grelha descarrega só a miniatura de 400 px, o detalhe a de 1200 px, e o original fica como fallback do `<img>` para browsers sem WebP; o upload é uma ação própria (`POST /products/{id}/image/`, gestores) e as URLs são só de leitura no serializer; alternativa rejeitada: um único campo WebP e redimensionamento no browser (descarrega 1200 px na grelha) ou conversão dentro de `save()` (reprocessa a cada gravação e mistura I/O de ficheiros com o modelo).

## Milestone 2 (M2) — Redesign editorial do frontend · Design e motion

Ideia central: a loja lê-se como uma revista de moda e usa-se como uma ferramenta — o espetáculo fica na montra (capa, catálogo, detalhe) e a caixa (saco, checkout, login, encomendas) é rápida e sem atrito. Nenhum contrato mudou: rotas, stores Pinia, cliente HTTP, tipos gerados e query params do URL são os mesmos.

### Design

- **Paleta "papel e tinta" com um único acento (vermelhão), em tokens com nomes de função** (`--c-accent`, `--c-positive`, `--c-negative`, `--c-caution`, `--c-info`) e modo escuro por `prefers-color-scheme` — o acento só aparece em texto grande, estrelas e na palavra em itálico da capa; texto pequeno usa `--c-accent-ink` (5.3:1). Alternativa rejeitada: manter a paleta slate/cobalto com nomes de cor (`--c-cobalt`, `--c-emerald`), que lia como template e não sobrevivia ao modo escuro.
- **Blocos sempre escuros com tokens próprios (`--c-night`, `--c-on-night`)** para rodapé, faixa de anúncio e lado editorial do login — `--c-ink` inverte no modo escuro (é a cor do texto), por isso um rodapé em `--c-ink` ficava branco no tema escuro. Alternativa rejeitada: reutilizar `--c-ink`/`--c-on-ink` e corrigir caso a caso com media queries.
- **Fundo de estúdio (`--c-media`) claro nos dois temas** atrás das peças — as figuras procedurais têm tecidos escuros e claros e uma fotografia real traz o seu próprio fundo; com o fundo de estúdio fixo a peça lê-se igual em claro e escuro. Alternativa rejeitada: escurecer os fundos no modo escuro, onde as peças pretas e azul-marinho desapareciam.
- **Tipografia: Bodoni Moda (títulos) + Hanken Grotesk (texto), self-hosted por `@fontsource-variable`, só o subset latino, `font-display: swap` e preload no build** — o didone dá a voz de capa de revista, o grotesco mantém formulários e tabelas legíveis; sem pedidos a terceiros (compatível com uma CSP `font-src 'self'`). Alternativa rejeitada: Inter por Google Fonts (mais um domínio no caminho crítico e a cara de todos os templates).
- **`.kicker` deixou de ser rótulo por cima de títulos** — fica para navegação, filtros e cabeçalhos de dados; a categoria do produto vive no breadcrumb e o 404 usa o próprio número como título. Alternativa rejeitada: o padrão "rótulo pequeno + título" em todas as secções.
- **Capa `ClothingRailHero` alimentada pela API (`GET /products/?in_stock=true`), no máximo sete peças** — o componente tinha peças escritas à mão e não era usado; agora pendura produtos reais com `ProductImage` e, se a API falhar ou vier vazia, fica só o título. Alternativa rejeitada: manter as peças fixas no frontend (produtos falsos) ou um hero com fotografia de stock.
- **Grelha editorial de 12 colunas só na primeira página sem filtros; grelha regular assim que há pesquisa, categoria, ordenação ou stock** — dois destaques (2×2) e um interlúdio de texto dão ritmo de revista, mas quem filtra quer comparar, não folhear. Alternativa rejeitada: a mesma grelha assimétrica em todos os resultados.
- **`ProductCard` continua com `defineProps<{ product: Product }>()`; o tamanho da imagem dos destaques vem por `provide/inject` (`CatalogTile`)** — o contrato do card e os seus testes não mudam e os destaques pedem a derivada de 1200 px. Alternativa rejeitada: acrescentar uma prop `variant` ao card.
- **Texto de marca que não existe fica como placeholder editável em `src/content/editorial.ts` (`[[TEXTO DA MARCA …]]`)** — a loja mostra o placeholder tal e qual, para ser impossível publicá-lo por engano. Alternativa rejeitada: inventar uma "história da marca", testemunhos ou números.
- **Descrição de recurso inventada removida do detalhe** — um produto sem `description` nem `attributes` diz "Este artigo ainda não tem descrição."; antes mostrava um texto fixo sobre "corte oversized". Alternativa rejeitada: manter o texto genérico em todos os produtos.
- **`ProductImage` em todo o lado (saco, checkout, recomendações, pesquisa, diálogo de remoção)**, com as URLs opcionais no tipo — as linhas do saco só guardam id e nome (a store `cart` não foi alterada), por isso caem na figura procedural. Alternativa rejeitada: mudar o snapshot da store para guardar URLs de imagem (contrato fora do âmbito).
- **Saco, checkout e encomendas sem molduras de cartão nem `backdrop-filter`** — filetes e espaço separam os grupos; o scrim é uma cor lisa. Alternativa rejeitada: cartões com borda e sombra em cada bloco e blur decorativo por trás dos modais.
- **Um link direto com filtros (`/products?search=tee`) acrescenta `#catalogo`** — abre no catálogo e não na capa; os query params ficam intactos. Alternativa rejeitada: esconder a capa quando há filtros (a página saltava ao filtrar).
- **`<main>` com `min-height: 100svh`** — o rodapé começa sempre abaixo da dobra; antes aparecia no ecrã enquanto uma rota lazy carregava e era empurrado a seguir (CLS 0,45 no detalhe, 0 depois). Alternativa rejeitada: skeletons de página inteira em cada rota.

### Motion

- **GSAP, ScrollTrigger, SplitText e Lenis num chunk lazy (`utils/motionEngine.ts`), atrás de uma fachada sem imports estáticos (`utils/motion.ts`)** — o chunk crítico desceu de 213,7 kB para 92,3 kB (77,6 → 31,7 kB gzip) e o motor (139,9 kB) só é pedido depois do primeiro render. Alternativa rejeitada: importar o GSAP no `main.ts`, como estava.
- **A abertura da capa é só CSS** (linhas do título em máscara, varão a desenhar-se, peças a deslizar e a balançar) — não espera por JavaScript de motion, por isso não atrasa o LCP (o título é o elemento LCP). Alternativa rejeitada: timeline GSAP na entrada, que obrigava a esconder o título até o motor chegar.
- **O conteúdo nasce visível; `v-reveal` só esconde o que está abaixo da dobra e só depois de o motor carregar** — se o chunk falhar, nada fica invisível. Alternativa rejeitada: classes `opacity: 0` no HTML à espera do JavaScript.
- **Lenis só com ponteiro fino e sem `prefers-reduced-motion`; parado por `setScrollLocked` enquanto um modal ou drawer está aberto** — em touch o scroll é o nativo; o `useOverlay` continua a ser o único dono do bloqueio. Alternativa rejeitada: Lenis em todos os dispositivos com `syncTouch`.
- **`prefers-reduced-motion: reduce` desliga parallax, reveals, a abertura da capa, a transição partilhada e o scroll suave** — o conteúdo aparece logo e fica visível; restam só mudanças de estado instantâneas. Alternativa rejeitada: apenas encurtar durações.
- **Cada animação vive num `gsap.context` revertido ao desmontar** (`useMotion` nos componentes, um contexto por elemento nas diretivas) — sem ScrollTriggers órfãos entre rotas. Alternativa rejeitada: `ScrollTrigger.getAll().forEach(kill)` global em cada navegação.
- **Transição partilhada card → detalhe com a View Transitions API, só para a frente** — o card clicado recebe o `view-transition-name` e o detalhe abre já com os dados do card; o Voltar do browser usa a transição de página normal e a posição de scroll guardada pelo router (verificado: volta ao mesmo `scrollY`). Sem suporte do browser a navegação é a de sempre. Alternativa rejeitada: um clone do card animado com GSAP FLIP, mais frágil com o histórico e com rotas lazy.
- **Cursor editorial aditivo** — um disco com rótulo ("Ver", "Zoom") por cima das peças, só em desktop com ponteiro fino; o cursor nativo nunca é escondido e o disco não aparece por cima de botões e campos. Alternativa rejeitada: substituir o cursor por `cursor: none` em toda a página.
- **Motion funcional na caixa** — saco, checkout, login e encomendas só têm feedback de estado (drawer, linhas, barra de envio, spinners); tamanho, quantidade e "Adicionar ao saco" não têm animação de entrada. Alternativa rejeitada: reveals e parallax também nos formulários.
- **Three.js não entrou** — a rotação das peças no varão faz-se com `transform` 3D em CSS; uma cena WebGL não acrescentava nada ao produto. Alternativa rejeitada: varão em WebGL num chunk lazy.
