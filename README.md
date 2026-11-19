# ISLA DWFA E-Commerce API (Milestone 1)

[![CI](https://github.com/DFRSfx/isla-dwfa-ecommerce/actions/workflows/ci.yml/badge.svg)](https://github.com/DFRSfx/isla-dwfa-ecommerce/actions/workflows/ci.yml)

**Desenvolvimento Web Full-stack Avançado** · Mestrado em Engenharia Informática · ISLA Gaia · 2026/27  
Docente: David Vaz ([@davidmgvaz](https://github.com/davidmgvaz))

---

## 👥 Grupo de Trabalho

| Nome | Número de Aluno | Utilizador GitHub | Recurso Atribuído (Ponto 9) | Ecrã na SPA (M2) |
|---|:---:|:---:|:---:|:---:|
| **Dinis Soares Paiva** | `a22607559` | [`dinispaiva`](https://github.com/dinispaiva) | `Review` (Avaliações de Produtos) | `/conta/avaliacoes` — "As minhas avaliações" (produtos por avaliar + gestão de avaliações) |
| **Dário Soares** | `a22609978` | [`DFRSfx`](https://github.com/DFRSfx) | `Coupon` (Cupões de Desconto) | `/gestao/cupoes` — Gestão de cupões (gestores) |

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
- O CI repete estes passos em cada push (job **Docker (compose.prod)**): sobe a stack, faz o seed e testa a API, a SPA, o `try_files` e os estáticos através do Nginx.

---

## 🔑 Credenciais de Demonstração (Seed)

Após executar `uv run python manage.py seed`, ficam disponíveis as seguintes contas de teste para autenticação JWT (`POST /api/v1/auth/token/`) ou Django Admin:

| Papel | Username | E-mail | Password | Descrição |
|---|---|---|:---:|---|
| **Gestor da Loja** | `gestor` | `gestor@example.com` | `pass1234` | Membro do grupo `gestores`. Acesso total à API e catálogo. |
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

Em cumprimento das diretrizes de integridade académica e boas práticas da unidade curricular:

- **Ferramentas utilizadas:** Google Gemini (Antigravity AI Assistant) e Claude Code (Anthropic).
- **Onde foram aplicadas:**
  - Auxílio na estruturação inicial dos modelos de domínio para os recursos adicionais (`Review` e `Coupon`) e respetivas constraints relacionais.
  - Implementação das suites de testes automatizados com `pytest` e fábricas `factory_boy`.
  - Elaboração da documentação técnica e arquitetural em `docs/m1.md` e `docs/decisions.md`.
  - Ficha 05 (Claude Code): Celery com Redis — `config/celery.py`, `config/settings/{base,test}.py`, `compose.yaml`, `shop/tasks.py` (recibo idempotente com `select_for_update` e retries; relatório com `PROGRESS`), `shop/services.py` (`transaction.on_commit` no `pay_order`), `shop/reports.py` + `shop/views.py` (`POST /reports/orders/` → 202, `GET /tasks/<id>/` só para o dono), migração `0007`, os testes em `shop/tests/test_async.py` e as decisões em `docs/decisions.md`. Verificado com `pytest`, `ruff`, `makemigrations --check`, `check --deploy` e um teste ponta a ponta com Redis e worker reais (email na consola do worker, `already-sent` na segunda entrega, `PROGRESS` → `SUCCESS`, 404 para outro utilizador).
  - Ficha 04 (Claude Code): auditoria do repositório contra o enunciado e correções com testes — `core/exceptions.py` (`invalid_params` aninhados), `shop/management/commands/seed.py` (idempotência, sem lookup por id), `conftest.py`, e no frontend `NewOrderView.vue` (erro de stock por linha), `stores/auth.ts` + `router/index.ts` (sessão expirada → `/login`), `api/client.ts` (retry do `openapi-fetch`), `LoginView.vue`, mais os testes em `frontend/src/tests/` e `docs/ficha-04.md`. O código gerado foi revisto pelo autor antes de cada commit.
  - M2 — Ecrã do Dinis (Antigravity AI / Gemini): implementação de ponta a ponta do recurso `Review` na SPA (`/conta/avaliacoes`). Decisões tomadas pelo autor: criação do filtro de backend `?mine=true` em `ReviewFilter` que filtra por `customer__user=request.user` em vez de expor o id interno de `Customer`; contrato OpenAPI gerado e tipos TypeScript sem escrita manual; visualização e imutabilidade de `product` em modo de edição (PATCH); cálculo reativo de produtos por avaliar a partir de encomendas pagas/enviadas; quatro estados por secção (`loading`, `error`, `empty`, `data`) com botão de retry; projeção de erros 400 por campo com acessibilidade (`aria-invalid`, `aria-describedby`); cobertura de testes com 6 testes Vitest em `MinhasAvaliacoesView.spec.ts` e 2 testes de guard em `routerGuard.spec.ts`. Validação: 100% dos testes unitários e de integração verdes (pytest e Vitest), verificação com linters (`ruff`, `oxlint`, `eslint`) e type-checking estrito (`vue-tsc`).
- **Como o código foi validado:**
  - Todo o código gerado foi inspecionado, revisto e testado manualmente pelos membros do grupo.
  - Cada correção da Ficha 04 começou por um teste que falhava e só foi aceite com toda a bateria verde: `uv run pytest` (108 passed), `ruff check` / `ruff format --check`, `makemigrations --check`, e no frontend `type-check`, `lint`, `test:unit` (103 testes) e `build`.
