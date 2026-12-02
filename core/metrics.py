"""Métricas Prometheus do domínio e de performance de pedidos (Ficha 06 · Opção A)."""

from prometheus_client import Counter, Histogram

# Métrica de negócio: incrementada apenas em transaction.on_commit (nunca conta rollbacks).
# Etiqueta de baixa cardinalidade (apenas "true" / "false", nunca um id de utilizador/encomenda).
ORDERS_PAID = Counter(
    "shop_orders_paid_total",
    "Total de encomendas pagas com sucesso",
    ["has_coupon"],
)

# Métricas por vista (nome da rota resolvida, nunca o URL cru com IDs).
REQUEST_DB_QUERIES = Histogram(
    "shop_request_db_queries",
    "Número de queries SQL executadas por pedido",
    ["view"],
    buckets=(1, 2, 3, 5, 8, 12, 20, 40, 80, 150, 300),
)

REQUEST_DB_DURATION_MS = Histogram(
    "shop_request_db_duration_ms",
    "Tempo total na base de dados por pedido (ms)",
    ["view"],
    buckets=(1, 2, 5, 10, 25, 50, 100, 250, 500, 1000),
)
