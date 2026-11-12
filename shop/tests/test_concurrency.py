import concurrent.futures
from decimal import Decimal

import pytest
from django.db import connection

from shop.factories import CustomerFactory, OrderFactory, OrderItemFactory, ProductFactory
from shop.models import Order, OrderStatus, Payment
from shop.services import OrderConflictError, create_order_with_items, pay_order


@pytest.mark.django_db(transaction=True)
def test_concurrent_payments_prevent_double_pay():
    """Teste de concorrência com threads reais:

    Garante que duas requisições simultâneas de pagamento para a mesma encomenda
    são serializadas via bloqueio pessimista (select_for_update).
    Resultado esperado: exatamente uma transação tem sucesso (200 OK)
    e a concorrente falha com OrderConflictError (409 Conflict).
    """
    if not connection.features.has_select_for_update:
        pytest.skip("Requer motor de base de dados com suporte a select_for_update (PostgreSQL)")

    customer = CustomerFactory.create()
    order = OrderFactory.create(customer=customer, status=OrderStatus.PENDING)
    product = ProductFactory.create(price=Decimal("49.99"))
    OrderItemFactory.create(order=order, product=product, quantity=1, unit_price=product.price)

    results = []
    errors = []

    def attempt_pay():
        try:
            # Garante conexão limpa para a thread
            connection.close()
            paid_order = pay_order(order)
            results.append(paid_order.status)
        except OrderConflictError as exc:
            errors.append(exc)
        finally:
            connection.close()

    # Dispara 2 threads em paralelo
    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as executor:
        futures = [executor.submit(attempt_pay), executor.submit(attempt_pay)]
        concurrent.futures.wait(futures)

    # Verificações estritas de concorrência
    assert len(results) == 1, "Exatamente uma transação deve ter sucesso"
    assert results[0] == OrderStatus.PAID
    assert len(errors) == 1, "A transação concorrente deve receber 409 Conflict"
    assert errors[0].status_code == 409
    assert "pending" in str(errors[0].detail).lower()

    # No banco de dados, o estado final tem de ser consistente
    order.refresh_from_db()
    assert order.status == OrderStatus.PAID
    assert Payment.objects.filter(order=order).count() == 1


@pytest.mark.django_db(transaction=True)
def test_concurrent_order_creation_prevents_stock_overselling():
    """Teste de concorrência na reserva de stock:

    Produto com apenas 1 unidade em stock. Dois clientes tentam submeter
    encomenda com 1 unidade no exato mesmo instante.
    O select_for_update() no produto deve serializar a verificação:
    exatamente um cliente reserva a unidade (stock vai a 0)
    e o segundo é rejeitado com erro de stock insuficiente (nunca fica negativo).
    """
    if not connection.features.has_select_for_update:
        pytest.skip("Requer motor de base de dados com suporte a select_for_update (PostgreSQL)")

    product = ProductFactory.create(stock=1, price=Decimal("120.00"))
    cust1 = CustomerFactory.create()
    cust2 = CustomerFactory.create()

    orders_created = []
    stock_errors = []

    def place_order(customer):
        try:
            connection.close()
            ord_obj = create_order_with_items(
                customer=customer,
                shipping_address="Rua da Concorrência, 123",
                items_data=[{"product": product, "quantity": 1}],
            )
            orders_created.append(ord_obj.id)
        except ValueError as exc:
            stock_errors.append(str(exc))
        finally:
            connection.close()

    # Dispara 2 compras simultâneas para a última unidade disponível
    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as executor:
        f1 = executor.submit(place_order, cust1)
        f2 = executor.submit(place_order, cust2)
        concurrent.futures.wait([f1, f2])

    # Apenas um conseguiu comprar
    assert len(orders_created) == 1, "Apenas um pedido pode reservar a última unidade"
    assert len(stock_errors) == 1, "O segundo pedido deve falhar por falta de stock"
    assert "insufficient stock" in stock_errors[0].lower()

    # Stock nunca pode ficar negativo
    product.refresh_from_db()
    assert product.stock == 0, "O stock final tem de ser exatamente 0, nunca negativo"
    assert Order.objects.filter(id__in=orders_created).count() == 1
