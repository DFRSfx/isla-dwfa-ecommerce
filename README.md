# ISLA DWFA E-Commerce — API REST + SPA Vue

[![CI](https://github.com/DFRSfx/isla-dwfa-ecommerce/actions/workflows/ci.yml/badge.svg)](https://github.com/DFRSfx/isla-dwfa-ecommerce/actions/workflows/ci.yml)

**Desenvolvimento Web Full-stack Avançado** · Mestrado em Engenharia Informática · ISLA Gaia · 2026/27  
Docente: David Vaz ([@davidmgvaz](https://github.com/davidmgvaz))

---

## 👥 Grupo de Trabalho

| Membro | Nº | GitHub | Recurso (M1) | Ecrã na SPA (M2 · ponto 9) | Correção de desempenho (M3 · ponto 6) |
|---|:---:|:---:|:---:|---|---|
| **Dinis Soares Paiva** | `a22607559` | [`dinispaiva`](https://github.com/dinispaiva) | `Review` (Avaliações) | `/conta/avaliacoes` — "As minhas avaliações" (cliente) | Índice composto `("status", "-created_at")` em `Order` (`418 → 0` linhas filtradas, [`028f533`](https://github.com/DFRSfx/isla-dwfa-ecommerce/commit/028f533)) |
| **Dário Soares** | `a22609978` | [`DFRSfx`](https://github.com/DFRSfx) | `Coupon` (Cupões) | `/gestao/cupoes` — gestão de cupões (só gestor) | Índice `-created_at` + `select_related("coupon")` + `Subquery` (`166 → 12.4 ms DB`, [`ee2e2b0`](https://github.com/DFRSfx/isla-dwfa-ecommerce/commit/ee2e2b0)) |

Relatório do M3: [`docs/m3.md`](docs/m3.md) e [`docs/relatorio.pdf`](docs/relatorio.pdf) · M2: [`docs/m2.md`](docs/m2.md) · Ficha 06: [`docs/ficha-06.md`](docs/ficha-06.md) · Trabalho de Investigação: ramo `research/final` (`docs/artigo-ti.pdf`).

---

## 🛒 Domínio, Papéis e Fluxo de Negócio

A API disponibiliza um backend completo e robusto para uma plataforma de comércio eletrónico:

### Entidades do Domínio (8 Entidades)
1. **`Category`**: agrupamento hierárquico do catálogo.
2. **`Product`**: artigos com controlo estrito de stock, preço e SKU único.
3. **`Customer`**: perfil de cliente associado ao utilizador Django (`AUTH_USER_MODEL`).
4. **`Order`**: encomendas com estados (`pending`, `paid`, `shipped`, `cancelled`).
5. **`OrderItem`**: linhas de encomenda com garantia de unicidade `(order, product)`.
6. **`Payment`**: registo atómico de pagamento com metadados para PSPs (Stripe).
7. **`Review` (Recurso Membro 1)**: avaliações de 1 a 5 estrelas e comentários, com regra de compra verificada obrigatória.
8. **`Coupon` (Recurso Membro 2)**: cupões de desconto em percentagem com controlo de validade temporal e limite de utilizações.

### Papéis e Matriz de Permissões
- **Anónimo (Público):** consulta da montra da loja (`/categories/`, `/products/`, `/reviews/`), visualização da documentação OpenAPI e Swagger UI.
- **Cliente (Dono):** criação aninhada de encomendas com reserva atómica de stock e rollback em caso de falha (`POST /orders/`), consulta e cancelamento das suas encomendas (`404` se tentar aceder a encomenda alheia), pagamento através da ação atómica com bloqueio `select_for_update` (`POST /orders/{id}/pay/`), submissão de avaliações aos artigos adquiridos (`POST /reviews/`) e validação de cupões (`POST /coupons/validate/`).
- **Gestor (Grupo `gestores`):** escrita no catálogo de produtos, visualização de todas as encomendas e transição para `shipped`, gestão completa de cupões (`/coupons/`), dados agregados de clientes e pagamentos, e moderação de avaliações.

---

## 🚀 Como Correr num Clone Limpo

### Requisitos Prévios
- Python 3.13+
- [uv](https://docs.astral.sh/uv/)
- Docker & Docker Compose v2
- Git

### Passo a Passo

```sh
# 1. Clonar o repositório
git clone https://github.com/DFRSfx/isla-dwfa-ecommerce.git
cd isla-dwfa-ecommerce

# 2. Configurar variáveis de ambiente
cp .env.example .env

# 3. Subir o PostgreSQL 16 e o Redis 7 (broker do Celery e cache)
docker compose up -d

# 4. Instalar dependências em ambiente virtual isolado com uv
uv sync

# 5. Executar migrações
uv run python manage.py migrate

# 6. Popular a base de dados com dados de demonstração (seed idempotente)
uv run python manage.py seed

# 7. Executar a suite de testes (pytest)
uv run pytest

# 8. Iniciar o servidor de desenvolvimento Django (Backend)
uv run python manage.py runserver

# 9. Iniciar o worker Celery (noutro terminal; recibos e relatórios; no Windows --pool=solo)
uv run celery -A config worker -l info --pool=solo

# 10. Iniciar o frontend SPA Vue 3 (noutro terminal)
cd frontend
npm install
npm run dev
```

- **Swagger UI:** [http://localhost:8000/api/docs/](http://localhost:8000/api/docs/)
- **Healthcheck:** [http://localhost:8000/api/health/](http://localhost:8000/api/health/)
- **Django Admin:** [http://localhost:8000/admin/](http://localhost:8000/admin/)

> [!NOTE]
> Se a porta 5432 estiver ocupada na sua máquina, altere no `compose.yaml` para `"5433:5432"` e no `.env` defina `DATABASE_URL=postgres://dwfa:dwfa@localhost:5433/dwfa`.

### Modo de produção local (um só comando)

Só precisa de Docker. Num clone limpo:

```sh
cp .env.example .env
docker compose -f compose.prod.yaml up --build -d --wait   # só devolve quando o backend está saudável (migrate feito)
docker compose -f compose.prod.yaml exec backend python manage.py seed
```

Abrir **http://localhost** (porta 80 ocupada? `HTTP_PORT=8080` no `.env`).

| Serviço | Imagem | O que faz |
|---|---|---|
| `frontend` | `frontend/Dockerfile` (Node → Nginx) | Serve o `dist/` da SPA; `try_files` devolve o `index.html` a qualquer rota da SPA (F5 em `/orders` funciona); encaminha `/api/` e `/admin/` para o backend; serve `/static/` e `/media/` |
| `backend` | `Dockerfile` (multi-stage, uv → Gunicorn) | Django em `config.settings.prod`; no arranque corre `migrate` e `collectstatic` (`docker/entrypoint.sh`) |
| `worker` | a mesma do backend | Celery: recibo de pagamento e exportação de relatórios (o recibo aparece nos logs: `docker compose -f compose.prod.yaml logs worker`) |
| `db` / `redis` | `postgres:16-alpine` / `redis:7-alpine` | Base de dados; cache (throttling) e broker |

- **Uma só origem:** a SPA é construída com `VITE_API_URL=""` e chama a API em `http://localhost/api/...` através do Nginx, por isso não há CORS em produção.
- **HTTPS:** as definições que o exigem (redirect, cookies `Secure`, HSTS) ficam ligadas por omissão e o `.env.example` desliga-as com `HTTPS_ENABLED=False`, porque o M2 corre em `http://localhost`.
- **Parar e apagar os dados:** `docker compose -f compose.prod.yaml down -v`.
- **Ver logs estruturados (JSON) em produção:** `docker compose -f compose.prod.yaml logs -f backend` (cada pedido emite `request_id`, `method`, `view`, `status`, `duration_ms`, `db_queries`, `db_ms` e `user_id`, sem PII) e `docker compose -f compose.prod.yaml logs -f worker` (recibos e exportações assíncronas).
- **Ver métricas Prometheus (rede interna, não exposto pelo Nginx):** `docker compose -f compose.prod.yaml exec backend python -c "import urllib.request; print(urllib.request.urlopen('http://localhost:8000/metrics').read().decode())" | grep shop_` (exibe `shop_orders_paid_total{has_coupon}` e histogramas de queries/latência).
- **Correr os testes E2E Playwright contra produção local:** `cd frontend && npm run test:e2e`.
- O CI repete estes passos em cada push (job **Docker (compose.prod)**): sobe a stack, faz o seed, valida smoke através do Nginx e corre os **3 testes Playwright E2E**.

---

## 🔑 Credenciais de Demonstração (Seed)

Após executar `uv run python manage.py seed`, ficam disponíveis as seguintes contas de teste para autenticação JWT (`POST /api/v1/auth/token/`) ou Django Admin:

| Papel | Username | E-mail | Password | Descrição |
|---|---|---|:---:|---|
| **Gestor da Loja** | `gestor` | `gestor@example.com` | `pass1234` | Membro do grupo `gestores`. Na SPA: menu da conta → **Gestão de cupões** (`/gestao/cupoes`). |
| **Cliente Ana (SPA Ficha 04)** | `ana` | `ana@example.com` | `pass1234` | Cliente com 10 encomendas para teste imediato de `/orders`. |
| **Cliente Bruno (Ficha 05)** | `bruno` | `bruno@example.com` | `pass1234` | Segundo cliente das verificações: 1 encomenda pendente e 1 paga; a tarefa da `ana` dá-lhe 404. |
| **Cliente 1** | `cliente1` | `cliente1@example.com` | `pass1234` | Cliente com histórico de encomendas e avaliações. |
| **Cliente 2** | `cliente2` | `cliente2@example.com` | `pass1234` | Cliente com encomendas pendentes e concluídas. |
| **Cliente 3** | `cliente3` | `cliente3@example.com` | `pass1234` | Cliente com encomendas concluídas e pagamentos. |

---

## 🛠️ Comandos do Dia a Dia

```sh
# Verificação de formatação e análise estática (Ruff)
uv run ruff check .
uv run ruff format --check .

# Executar testes com relatório detalhado
uv run pytest -v

# Gerar e verificar migrações
uv run python manage.py makemigrations --check --dry-run
uv run python manage.py migrate

# Regenerar schema OpenAPI 3.0 commitado
uv run python manage.py spectacular --file schema.yaml

# Validação estrita de deploy em produção
uv run python manage.py check --deploy --settings=config.settings.prod
```

---

## 🤖 Declaração de Uso de Inteligência Artificial

**Ferramentas:** Google Gemini (Antigravity) e Claude Code (Anthropic).

Por bloco de trabalho: **o que nós decidimos**, **o que a IA gerou** e **como foi verificado**. Os commits estão nas nossas contas; a IA não aparece como co-autora, por isso é aqui que fica registado o que ela fez. Na defesa explicamos e alteramos qualquer linha, incluindo as geradas.

| Bloco · onde | O que nós decidimos / fizemos | O que a IA gerou (ferramenta) | Como foi verificado |
|---|---|---|---|
| **M1** · modelos `Review`/`Coupon`, testes `pytest` + `factory_boy`, `docs/m1.md`, `docs/decisions.md` | Definição do domínio, regras de negócio (compra verificada, unicidade de cupão e limites) e matriz de permissões | Estrutura inicial dos modelos e constraints, suites de testes, documentação (Gemini) | `uv run pytest`, `ruff check`/`format`, `makemigrations --check`, `check --deploy` e testes manuais via Swagger |
| **SPA base e visual** · `frontend/` ([16acb08](https://github.com/DFRSfx/isla-dwfa-ecommerce/commit/16acb08), [3152266](https://github.com/DFRSfx/isla-dwfa-ecommerce/commit/3152266)) | Arquitetura de rotas, fluxo de compra, design tokens próprios (sem biblioteca UI) e remoção posterior de GSAP/Lenis ([#15](https://github.com/DFRSfx/isla-dwfa-ecommerce/pull/15)) | Estrutura inicial Vue 3 + Pinia, estilos e componentes de carrinho/checkout (Gemini / Claude Code) | `type-check`, `lint`, `test:unit`, `build` e navegação completa na SPA contra a API local |
| **Ficha 04 · auditoria** · `core/exceptions.py`, `seed.py`, `conftest.py`, `NewOrderView.vue`, `stores/auth.ts`, `router/index.ts`, `api/client.ts`, `LoginView.vue` ([#5](https://github.com/DFRSfx/isla-dwfa-ecommerce/pull/5)) | Priorização dos requisitos do enunciado e revisão de cada correção antes de cada commit | Auditoria contra o enunciado, correções e testes (Claude Code) | Cada correção começou por um teste a falhar; bateria completa verde; fluxo percorrido na app real (guard, login, pagar, 409, erro de stock na linha) |
| **Ficha 04 · feedback** · ciclo 401 num só sítio, `api/client.ts` ([#8](https://github.com/DFRSfx/isla-dwfa-ecommerce/pull/8)) | Decisão de centralizar o refresh/retry em `sendWithAuth()` seguindo o feedback do docente | Refactor e 13 testes de caracterização (Claude Code) | Testes escritos contra o código antigo antes do refactor; na app, access inválido → 401 → refresh → repetição 200 |
| **Ficha 05** · Celery, `shop/tasks.py`, `reports.py`, migração `0007` ([#9](https://github.com/DFRSfx/isla-dwfa-ecommerce/pull/9)) | Escolha dos fluxos assíncronos (recibo idempotente e relatório com progresso) e isolamento por dono | Tarefas, endpoints 202, testes `test_async.py` (Claude Code) | `pytest`, `ruff`, `check --deploy`; ponta a ponta com Redis e worker reais (`already-sent` na 2.ª entrega, `PROGRESS` → `SUCCESS`, 404 a outro utilizador) |
| **M2 · imagens** · `shop/media.py`, `ProductImage.vue` ([#4](https://github.com/DFRSfx/isla-dwfa-ecommerce/pull/4)) | Escolha de derivadas WebP (1200 px / 400 px), limites de segurança (5 MB / 40 MP) e fallback procedural | Pipeline WebP e testes (Claude Code) | `pytest` e Vitest; upload real servido pelo Nginx (`200 image/webp`) |
| **M2 · ponto 8** · `Dockerfile`, `frontend/Dockerfile`, `nginx.conf`, `compose.prod.yaml`, job Docker no CI, ações em Node 24 ([#10](https://github.com/DFRSfx/isla-dwfa-ecommerce/pull/10), [#13](https://github.com/DFRSfx/isla-dwfa-ecommerce/pull/13), [#6](https://github.com/DFRSfx/isla-dwfa-ecommerce/pull/6)) | Arquitetura de origem única atrás do Nginx, healthchecks (`up --wait`) e flag `HTTPS_ENABLED` | Imagens, Nginx, compose, healthcheck (Claude Code) | Clone limpo (`down -v` → `up --wait` → `seed`) e smoke através do Nginx; o CI repete-o em cada push |
| **M2 · ecrã de cupões** (Dário) · `GestaoCuponsView.vue`, router, menu, correções em `CouponSerializer` ([#11](https://github.com/DFRSfx/isla-dwfa-ecommerce/pull/11)) | Restrição ao papel `gestores`, imutabilidade de código/desconto e explicação do estado de validade | Ecrã, testes Vitest, correções do serializer (Claude Code) | Testes dos bugs escritos antes da correção (500 e 200 → 400); na app com `ana` (403, sem link) e `gestor` (criar, erros por campo, desativar); API parada → erro com retry |
| **M2 · ponto 2** · `types.ts`, `Product.attributes`, `Problem` no OpenAPI ([#12](https://github.com/DFRSfx/isla-dwfa-ecommerce/pull/12)) | Política de zero tipos da API escritos à mão e validação automática no CI | Aliases gerados, migração `0008`, verificação no CI (Claude Code) | Campo mudado na API → `vue-tsc` falha onde é usado; reposto → 0 erros |
| **M2 · ecrã de Review** (Dinis) · `shop/filters.py`, `MinhasAvaliacoesView.vue`, moderação em `ProductView.vue`, testes ([#16](https://github.com/DFRSfx/isla-dwfa-ecommerce/pull/16)) | Decisão do filtro `?mine=true`, imutabilidade de `product` na edição, paginação, moderação por gestor, revisão e correções em par | Implementação do filtro, ecrã, testes pytest/Vitest, moderação e correções da review (Gemini / Antigravity) | `pytest`, `ruff`, `vue-tsc`, `lint`, Vitest (10 testes em `MinhasAvaliacoesView.spec.ts` + 2 de guard + 4 em `ProductView.spec.ts`) e `build`; CI verde |
| **Documentação M2** · `docs/m2.md`, este README, `docs/decisions.md` ([#14](https://github.com/DFRSfx/isla-dwfa-ecommerce/pull/14)) | Revisão de conteúdo, preenchimento das contribuições e validação conjunta antes da assinatura | Rascunho e consolidação a partir dos PRs e do histórico (Claude Code / Gemini) | Todos os links de commits e PRs conferidos contra a `main` |
| **M3 · Ficha 06 + UI assíncrona + Playwright** (Dário) · `core/logs.py`, `core/metrics.py`, `core/middleware.py`, `OrdersView.vue`, `GestaoCuponsView.spec.ts`, `playwright.config.ts`, `cliente-encomenda.spec.ts`, `docs/m3.md`, `docs/relatorio.pdf` ([#22](https://github.com/DFRSfx/isla-dwfa-ecommerce/pull/22), [#23](https://github.com/DFRSfx/isla-dwfa-ecommerce/pull/23), [#24](https://github.com/DFRSfx/isla-dwfa-ecommerce/pull/24)) | Escolha da Opção A (`django-prometheus`), otimização de `/orders/`, UX de progresso/retry na exportação `202` e escolha de Playwright E2E no CI | Implementação inicial dos ficheiros, testes Vitest/E2E, workflow CI e rascunho da documentação/PDF (Gemini / Antigravity) | `pytest` (160 testes em PostgreSQL 16), `EXPLAIN (ANALYZE, BUFFERS)`, `type-check`, `lint`, `vitest` (160 testes), `build` e CI verde nos 3 jobs incluindo Playwright real contra `compose.prod.yaml` |
| **M3 · Ficha 06 + testes + E2E gestor** (Dinis) · migração `0012`, `test_performance.py`, `docs/ficha-06.md`, `MinhasAvaliacoesView.spec.ts`, `gestor-cupoes.spec.ts` ([#22](https://github.com/DFRSfx/isla-dwfa-ecommerce/pull/22), [#25](https://github.com/DFRSfx/isla-dwfa-ecommerce/pull/25), [#26](https://github.com/DFRSfx/isla-dwfa-ecommerce/pull/26)) | Otimização de `?status=pending`, validação `EXPLAIN`, desenho dos testes de recusa/retry em avaliações e do fluxo E2E do gestor | Apoio na geração dos testes Vitest e Playwright e revisão da documentação (Gemini / Antigravity) | Revisão de código em PRs (#23, #24, #25, #26), correção do seletor `Cupões de desconto` após review e CI verde em todos os jobs |

Fora da `main`: o redesign visual do PR [#7](https://github.com/DFRSfx/isla-dwfa-ecommerce/pull/7) (gerado com Claude Code) foi fechado sem merge.
