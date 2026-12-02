# Ficha 06 — Performance e Observabilidade

- **Ramo:** `ficha-06`
- **Volume da base de dados (PostgreSQL 16):** `50 037` encomendas (`shop_order`) e `100 072` linhas (`shop_orderitem`), geradas via `python manage.py seed_big --orders 50000` (distribuição realista: ~2% `pending`, 70% `paid`, 20% `shipped`, 8% `cancelled`, ~30% com cupão, datas nos últimos 180 dias).
- **Ferramenta de medição:** `scripts/measure.py` (3 pedidos de aquecimento + 30 pedidos medidos por endpoint, utilizador `gestor`, leitura do cabeçalho `Server-Timing` emitido por `RequestLogMiddleware`).

---

## Parte 1 — Medição de Base (Passo 3)

Medições recolhidas antes de qualquer otimização sobre o volume acima (`50 037` encomendas / `100 072` linhas):

| Endpoint | Queries | DB mediana (ms) | DB p95 (ms) | Cliente mediana (ms) | Cliente p95 (ms) | Diagnóstico inicial |
|---|---:|---:|---:|---:|---:|---|
| `GET /api/v1/orders/` | 5 | 166.0 | 197.3 | 215.5 | 253.6 | `JOIN` + `GROUP BY` + `Sort` sobre todas as 50 037 encomendas / 100 072 linhas antes do `LIMIT 20` (sem índice em `-created_at`, `annotate(Sum)` global). |
| `GET /api/v1/orders/?status=pending` | 14 | 30.2 | 39.0 | 71.4 | 101.2 | N+1 em `shop_coupon` (1 query extra por encomenda com cupão na página) + `Seq Scan` em `shop_order` ao filtrar por `status` e ordenar por `-created_at`. |
| `GET /api/v1/products/` | 3 | 5.7 | 9.9 | 30.1 | 68.0 | Estável (volume reduzido de produtos, sem N+1). |
| `GET /api/v1/reviews/` | 3 | 7.7 | 12.1 | 47.8 | 68.3 | Sem N+1; candidato a índice composto `(product, -created_at)` quando o catálogo crescer. |
| `GET /api/v1/coupons/` | 4 | 6.6 | 10.7 | 43.9 | 60.5 | Estável (`select_related` já limpo). |

---

## Parte 2 — Correções Individuais (Passo 7)

| Elemento | Endpoint | Antes (queries · db_mediana · cliente_mediana · p95) | Depois (queries · db_mediana · cliente_mediana · p95) | Correção | Commit |
|---|---|---|---|---|---|
| **Dário Soares (`DFRSfx`)** | `GET /api/v1/orders/` | `5 queries · 166.0 ms DB · 215.5 ms cli (p95 253.6 ms)` | `5 queries · 12.4 ms DB · 50.4 ms cli (p95 74.2 ms)` (**−92.5% DB / 13× mais rápido**) | Índice `shop_order_created_desc_idx` em `(-created_at)` + `select_related("customer__user", "coupon")` (também eliminou o N+1 de `14 → 5 queries` em `?status=pending`) + substituição de `annotate(Sum)` global por `Subquery` correlacionada avaliada só nas 20 linhas da página + teste `test_order_list_query_count_does_not_grow`. | [`ee2e2b0`](https://github.com/DFRSfx/isla-dwfa-ecommerce/commit/ee2e2b0) |
| **Dinis Soares Paiva (`dinispaiva`)** | `GET /api/v1/orders/?status=pending` | `5 queries · 8.5 ms DB (p95 10.7 ms) · 67.2 ms cli (p95 100.8 ms)` | `5 queries · 7.2 ms DB (p95 8.6 ms) · 66.6 ms cli (p95 94.5 ms)` (**−15.3% DB mediana / −19.6% DB p95**) | Índice composto `shop_order_status_created_idx` em `("status", "-created_at")` para eliminar `Rows Removed by Filter` ao filtrar por estado + ordenação descendente, mais teste `test_order_pending_filter_query_count_does_not_grow`. | [`028f533`](https://github.com/DFRSfx/isla-dwfa-ecommerce/commit/028f533) |

### Evidência `EXPLAIN (ANALYZE, BUFFERS)` — Dário (`GET /api/v1/orders/`)

- **Antes (`ee2e2b0^`):** `Limit (20)` sobre `Sort (created_at DESC)` sobre `GroupAggregate` + `Hash Left Join` de `50 037` encomendas com `100 072` linhas (`Seq Scan on shop_order` + `Seq Scan on shop_orderitem`).
  - `Buffers: shared hit=2075` · **`Execution Time: 142.856 ms`**
- **Depois (`ee2e2b0`):** `Limit (20)` diretamente sobre `Index Scan using shop_order_created_desc_idx on shop_order` com `SubPlan 1 (loops=20)` via índice `shop_orderitem_order_id_*`.
  - `Buffers: shared hit=122 read=2` (**17× menos buffers**) · **`Execution Time: 0.266 ms`** (**537× mais rápido na query principal**)

### Evidência `EXPLAIN (ANALYZE, BUFFERS)` — Dinis (`GET /api/v1/orders/?status=pending`)

- **Antes (`028f533^`):** `Limit (20)` sobre `Index Scan using shop_order_created_desc_idx on shop_order` com `Filter: ((status)::text = 'pending'::text)` e `Rows Removed by Filter: 418`.
  - `Buffers: shared hit=10` · **`Execution Time: 0.095 ms`**
- **Depois (`028f533`):** `Limit (20)` diretamente sobre `Index Scan using shop_order_status_created_idx on shop_order` com `Index Cond: ((status)::text = 'pending'::text)` e **0** linhas descartadas por filtro.
  - `Buffers: shared hit=7` · **`Execution Time: 0.066 ms`**

---

## Parte 3 — Observabilidade Escolhida (Opção A)

Escolhemos a **Opção A (`django-prometheus` + `/metrics` interno + métrica de negócio)**, implementada no commit [`927a427`](https://github.com/DFRSfx/isla-dwfa-ecommerce/commit/927a427):

- **Registo estruturado (`core/logs.py` e `core/middleware.py`):** cada pedido regista em JSON de uma linha (`LOG_JSON=true` em produção; texto legível em dev) `request_id`, `method`, `view`, `status`, `duration_ms`, `db_queries`, `db_ms` e `user_id` (sem email, tokens ou PII), emitindo `Server-Timing` e `X-Request-ID`.
- **Métricas Prometheus (`core/metrics.py` e `/metrics`):**
  - `shop_orders_paid_total{has_coupon="true|false"}` (`Counter`, cardinalidade limitada a 2 valores) incrementado exclusivamente dentro de `transaction.on_commit(...)` em `shop/services.py:pay_order`, garantindo que pagamentos revertidos ou em conflito (`409`) nunca inflam o contador.
  - `shop_request_db_queries` e `shop_request_db_duration_ms` (`Histogram`, label `view`) para monitorizar regressões de queries e latência de BD por endpoint.
  - Endpoint `/metrics` exposto apenas no backend Django (`config/urls.py`) e **não** encaminhado pelo `frontend/nginx.conf`, ficando acessível apenas na rede interna de contentores (pronto para scraping no M3).
- **Porquê Opção A:** dá-nos métricas quantitativas de negócio e de BD já prontas a ligar a Prometheus/Grafana no M3 sem introduzir dependências externas pesadas no M2/Ficha 06, complementando os logs JSON estruturados e os testes automáticos de contagem de queries.

---

## Checklist de Verificação

- `uv run ruff format --check .` e `uv run ruff check .` — **0 erros**
- `uv run python manage.py makemigrations --check --dry-run` — **sem migrações em falta**
- `uv run python manage.py check --deploy --settings=config.settings.prod` — **0 avisos**
- `uv run pytest -q` (PostgreSQL 16) — **160 testes a passar** (incluindo `shop/tests/test_performance.py`)
- Ambas as partes individuais (Dário e Dinis) concluídas e medidas; pronto para merge do PR #22 e criação da tag `ficha-06`.
