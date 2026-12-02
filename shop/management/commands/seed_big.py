"""Gera dados em volume para medições de performance (Ficha 06 · Passo 2).

Cria >= 50 000 encomendas + 2 linhas por encomenda (100 000 OrderItems) com:
- distribuição desigual de estados (2% pending, 70% paid, 20% shipped, 8% cancelled),
- datas `created_at` espalhadas pelos últimos 180 dias,
- cupão associado em ~30% das encomendas (expõe N+1 em `coupon` se não houver select_related).

O `seed` de demonstração do M2 mantém-se inalterado.
"""

from django.core.management import call_command
from django.core.management.base import BaseCommand
from django.db import connection, transaction

from shop.models import Coupon, Customer, Order, OrderItem, Product

BIG_ORDERS_SQL = """
WITH customers AS (
    SELECT array_agg(id ORDER BY id) AS ids FROM shop_customer
),
products AS (
    SELECT array_agg(id ORDER BY id) AS ids,
           array_agg(price ORDER BY id) AS prices
    FROM shop_product
),
coupons AS (
    SELECT array_agg(id ORDER BY id) AS ids FROM shop_coupon
),
inserted_orders AS (
    INSERT INTO shop_order (
        customer_id, coupon_id, status, shipping_address,
        created_at, updated_at, paid_at, shipped_at, cancelled_at
    )
    SELECT
        c.ids[1 + (g %% array_length(c.ids, 1))],
        CASE
            WHEN cp.ids IS NOT NULL AND (g %% 10) < 3
            THEN cp.ids[1 + (g %% array_length(cp.ids, 1))]
            ELSE NULL
        END,
        CASE
            WHEN (g %% 100) < 2  THEN 'pending'
            WHEN (g %% 100) < 72 THEN 'paid'
            WHEN (g %% 100) < 92 THEN 'shipped'
            ELSE 'cancelled'
        END,
        'Rua Volume ' || g || ', Vila Nova de Gaia',
        ts,
        ts,
        CASE WHEN (g %% 100) BETWEEN 2 AND 91 THEN ts + interval '5 minutes' ELSE NULL END,
        CASE WHEN (g %% 100) BETWEEN 72 AND 91 THEN ts + interval '2 days' ELSE NULL END,
        CASE WHEN (g %% 100) >= 92 THEN ts + interval '1 hour' ELSE NULL END
    FROM generate_series(1, %s) AS g
    CROSS JOIN customers c
    CROSS JOIN coupons cp
    CROSS JOIN LATERAL (
        SELECT NOW() - ((g::numeric / %s) * interval '180 days') AS ts
    ) t
    RETURNING id
)
INSERT INTO shop_orderitem (order_id, product_id, quantity, unit_price)
SELECT
    o.id,
    p.ids[1 + ((o.id + slot) %% array_length(p.ids, 1))],
    1 + ((o.id + slot) %% 3),
    p.prices[1 + ((o.id + slot) %% array_length(p.prices, 1))]
FROM inserted_orders o
CROSS JOIN (VALUES (0), (1)) AS s(slot)
CROSS JOIN products p;
"""


class Command(BaseCommand):
    help = "Gera dados em volume (por omissão 50 000 encomendas e 100 000 linhas) para a Ficha 06."

    def add_arguments(self, parser):
        parser.add_argument(
            "--orders",
            type=int,
            default=50_000,
            help="Número de encomendas a acrescentar (default: 50000).",
        )

    def handle(self, *args, **options):
        count = options["orders"]
        if (
            Customer.objects.count() == 0
            or Product.objects.count() == 0
            or Coupon.objects.count() == 0
        ):
            self.stdout.write("Base vazia: a correr `seed` primeiro...")
            call_command("seed")

        if connection.vendor != "postgresql":
            self.stderr.write(
                self.style.ERROR("seed_big requer PostgreSQL (usa generate_series em SQL).")
            )
            return

        with transaction.atomic(), connection.cursor() as cursor:
            cursor.execute(BIG_ORDERS_SQL, [count, count])

        self.stdout.write(
            self.style.SUCCESS(
                f"seed_big: +{count} orders "
                f"({Order.objects.count()} orders, {OrderItem.objects.count()} items no total)."
            )
        )
