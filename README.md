# ISLA DWFA E-Commerce API (Milestone 1)

[![CI](https://github.com/DFRSfx/isla-dwfa-ecommerce/actions/workflows/ci.yml/badge.svg)](https://github.com/DFRSfx/isla-dwfa-ecommerce/actions/workflows/ci.yml)

**Desenvolvimento Web Full-stack Avançado** · Mestrado em Engenharia Informática · ISLA Gaia · 2026/27  
Docente: David Vaz ([@davidmgvaz](https://github.com/davidmgvaz))

---

## 👥 Grupo de Trabalho

| Nome | Número de Aluno | Utilizador GitHub | Recurso Atribuído (Ponto 9) |
|---|:---:|:---:|:---:|
| **Dinis Soares Paiva** | `a22607559` | [`dinispaiva`](https://github.com/dinispaiva) | `Review` (Avaliações de Produtos) |
| **Dário Soares** | `a22609978` | [`DFRSfx`](https://github.com/DFRSfx) | `Coupon` (Cupões de Desconto) |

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

# 3. Subir a base de dados PostgreSQL 16
docker compose up -d

# 4. Instalar dependências em ambiente virtual isolado com uv
uv sync

# 5. Executar migrações
uv run python manage.py migrate

# 6. Popular a base de dados com dados de demonstração (seed idempotente)
uv run python manage.py seed

# 7. Executar a suite de testes (92 testes com pytest)
uv run pytest

# 8. Iniciar o servidor de desenvolvimento Django (Backend)
uv run python manage.py runserver

# 9. Iniciar o frontend SPA Vue 3 (num segundo terminal)
cd frontend
npm install
npm run dev
```

- **Swagger UI:** [http://localhost:8000/api/docs/](http://localhost:8000/api/docs/)
- **Healthcheck:** [http://localhost:8000/api/health/](http://localhost:8000/api/health/)
- **Django Admin:** [http://localhost:8000/admin/](http://localhost:8000/admin/)

> [!NOTE]
> Se a porta 5432 estiver ocupada na sua máquina, altere no `compose.yaml` para `"5433:5432"` e no `.env` defina `DATABASE_URL=postgres://dwfa:dwfa@localhost:5433/dwfa`.

---

## 🔑 Credenciais de Demonstração (Seed)

Após executar `uv run python manage.py seed`, ficam disponíveis as seguintes contas de teste para autenticação JWT (`POST /api/v1/auth/token/`) ou Django Admin:

| Papel | Username | E-mail | Password | Descrição |
|---|---|---|:---:|---|
| **Gestor da Loja** | `gestor` | `gestor@example.com` | `pass1234` | Membro do grupo `gestores`. Acesso total à API e catálogo. |
| **Cliente Ana (SPA Ficha 04)** | `ana` | `ana@example.com` | `pass1234` | Cliente com 10 encomendas para teste imediato de `/orders`. |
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
  - Ficha 04 (Claude Code): auditoria do repositório contra o enunciado e correções com testes — `core/exceptions.py` (`invalid_params` aninhados), `shop/management/commands/seed.py` (idempotência, sem lookup por id), `conftest.py`, e no frontend `NewOrderView.vue` (erro de stock por linha), `stores/auth.ts` + `router/index.ts` (sessão expirada → `/login`), `api/client.ts` (retry do `openapi-fetch`), `LoginView.vue`, mais os testes em `frontend/src/tests/` e `docs/ficha-04.md`. O código gerado foi revisto pelo autor antes de cada commit.
  - M2 — redesign editorial do frontend (Claude Code): tokens e tipografia (`frontend/src/assets/tokens.css`, `fonts.css`, `main.css`), sistema de motion (`frontend/src/utils/motion.ts`, `motionEngine.ts`, `pageMorph.ts`, `cursor.ts`, `composables/useMotion.ts`, `directives/motion.ts`), a capa `ClothingRailHero.vue`, `CatalogTile.vue`, `CursorFollower.vue`, o redesenho das vistas (`ProductsView`, `ProductView`, `NewOrderView`, `LoginView`, `OrdersView`, `NotFoundView`) e dos componentes de `frontend/src/components/`, os testes novos em `frontend/src/tests/` (`motion`, `pageMorph`, `ClothingRailHero`, `ProductsView`) e a secção M2 de design e motion em `docs/decisions.md`. Rotas, stores, cliente HTTP e tipos gerados não foram alterados.
- **Como o código foi validado:**
  - Todo o código gerado foi inspecionado, revisto e testado manualmente pelos membros do grupo.
  - Cada correção da Ficha 04 começou por um teste que falhava e só foi aceite com toda a bateria verde: `uv run pytest` (108 passed), `ruff check` / `ruff format --check`, `makemigrations --check`, e no frontend `type-check`, `lint`, `test:unit` (103 testes) e `build`.
  - No redesign do M2 nenhum teste existente foi apagado ou enfraquecido (os 108 anteriores passam sem alterações) e foram acrescentados 50; cada passo foi aceite com `type-check`, `lint`, `test:unit` (158 testes) e `build` limpos, mais um percurso manual na aplicação a correr (catálogo → pesquisa → detalhe → saco → checkout → login → encomendas → pagar) a 375, 768, 1280 e 1920 px, sem overflow horizontal nem erros na consola. A revisão humana é feita no pull request antes do merge.
