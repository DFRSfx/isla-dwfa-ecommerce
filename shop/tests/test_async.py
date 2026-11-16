"""Ficha 05 — tarefa Celery do recibo · Celery tasks.

PT: sem Redis — `config/settings/test.py` põe o Celery em modo eager, os resultados e a
cache em memória, por isso as tarefas correm dentro do teste.
EN: no Redis — `config/settings/test.py` runs Celery eagerly with in-memory results and
cache, so tasks execute inside the test.
"""

from unittest import mock

import pytest
from django.core import mail
from rest_framework.test import APIClient

from shop.factories import OrderFactory, OrderItemFactory, PaymentFactory
from shop.models import OrderStatus, Payment, PaymentStatus
from shop.tasks import (
    ALREADY_SENT,
    NO_PAYMENT,
    SENT,
    send_order_receipt,
)


def client_for(user):
    api = APIClient()
    api.force_authenticate(user=user)
    return api


def paid_order(**payment_kwargs):
    order = OrderFactory(status=OrderStatus.PAID)
    OrderItemFactory(order=order, quantity=2, unit_price="10.00")
    PaymentFactory(order=order, amount="20.00", status=PaymentStatus.COMPLETED, **payment_kwargs)
    return order


# --- Parte 1: recibo · receipt ---------------------------------------------------------


@pytest.mark.django_db
def test_receipt_task_is_idempotent():
    """Duas entregas da mesma mensagem: um único email · two deliveries, one email."""
    order = paid_order()

    assert send_order_receipt.delay(order.pk).get() == SENT
    assert send_order_receipt.delay(order.pk).get() == ALREADY_SENT

    assert len(mail.outbox) == 1
    assert mail.outbox[0].to == [order.customer.user.email]
    assert f"#{order.pk}" in mail.outbox[0].subject
    assert Payment.objects.get(order=order).receipt_sent_at is not None


@pytest.mark.django_db
def test_pay_enqueues_receipt_only_on_commit(django_capture_on_commit_callbacks):
    """O pay agenda o recibo no on_commit, não dentro da transação · queued on commit."""
    order = OrderFactory(status=OrderStatus.PENDING)
    OrderItemFactory(order=order, quantity=1, unit_price="15.00")
    client = client_for(order.customer.user)

    with mock.patch("shop.services.send_order_receipt.delay") as delay:
        with django_capture_on_commit_callbacks(execute=False) as callbacks:
            response = client.post(f"/api/v1/orders/{order.pk}/pay/")
        assert response.status_code == 200
        # Antes do commit nada foi enfileirado · nothing queued before the commit
        delay.assert_not_called()
        assert len(callbacks) == 1

        callbacks[0]()
        delay.assert_called_once_with(order.pk)


@pytest.mark.django_db
def test_pay_sends_receipt_after_commit(django_capture_on_commit_callbacks):
    """Caminho feliz completo: pagar → commit → worker → email · full happy path."""
    order = OrderFactory(status=OrderStatus.PENDING)
    OrderItemFactory(order=order, quantity=1, unit_price="15.00")
    client = client_for(order.customer.user)

    with django_capture_on_commit_callbacks(execute=True):
        response = client.post(f"/api/v1/orders/{order.pk}/pay/")

    assert response.status_code == 200
    assert len(mail.outbox) == 1
    assert Payment.objects.get(order=order).receipt_sent_at is not None


@pytest.mark.django_db
def test_failed_send_does_not_mark_receipt_as_sent():
    """Se o envio falha, receipt_sent_at reverte e a próxima entrega envia · rollback."""
    order = paid_order()

    with mock.patch("shop.tasks.send_mail", side_effect=ValueError("smtp down")):
        with pytest.raises(ValueError):
            send_order_receipt.delay(order.pk)
    assert Payment.objects.get(order=order).receipt_sent_at is None

    assert send_order_receipt.delay(order.pk).get() == SENT
    assert len(mail.outbox) == 1


@pytest.mark.django_db
def test_receipt_skips_orders_without_completed_payment():
    """Encomenda por pagar não gera recibo · no receipt for an unpaid order."""
    order = OrderFactory(status=OrderStatus.PENDING)
    PaymentFactory(order=order, status=PaymentStatus.PENDING)

    assert send_order_receipt.delay(order.pk).get() == NO_PAYMENT
    assert mail.outbox == []


def test_receipt_task_retries_with_backoff():
    """Falhas transitórias de SMTP/rede repetem com backoff, no máximo 3 vezes."""
    from smtplib import SMTPException

    assert SMTPException in send_order_receipt.autoretry_for
    assert send_order_receipt.retry_backoff is True
    assert send_order_receipt.max_retries == 3
