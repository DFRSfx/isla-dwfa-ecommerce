"""Ficha 05 — tarefas Celery (recibo) e relatório em segundo plano · Celery tasks.

PT: sem Redis — `config/settings/test.py` põe o Celery em modo eager, os resultados e a
cache em memória, por isso as tarefas correm dentro do teste.
EN: no Redis — `config/settings/test.py` runs Celery eagerly with in-memory results and
cache, so tasks execute inside the test.
"""

from unittest import mock

import pytest
from django.contrib.auth.models import Group
from django.core import mail
from rest_framework.test import APIClient

from accounts.factories import UserFactory
from shop.factories import CustomerFactory, OrderFactory, OrderItemFactory, PaymentFactory
from shop.models import OrderStatus, Payment, PaymentStatus
from shop.tasks import (
    ALREADY_SENT,
    NO_PAYMENT,
    SENT,
    export_orders_report,
    send_order_receipt,
)


def client_for(user):
    api = APIClient()
    api.force_authenticate(user=user)
    return api


def make_gestor():
    gestor = UserFactory()
    gestor.groups.add(Group.objects.get(name="gestores"))
    return gestor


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


# --- Parte 2: relatório 202 + estado · report 202 + state --------------------------------


@pytest.mark.django_db
def test_report_returns_202_and_owner_reads_own_summary():
    """POST → 202 com status_url e Location; o dono lê SUCCESS só com as suas encomendas."""
    ana = CustomerFactory()
    for _ in range(3):
        OrderItemFactory(order=OrderFactory(customer=ana), quantity=1, unit_price="5.00")
    OrderFactory(customer=ana, status=OrderStatus.CANCELLED)
    OrderFactory()  # de outro cliente · someone else's
    client = client_for(ana.user)

    response = client.post("/api/v1/reports/orders/")

    assert response.status_code == 202
    body = response.json()
    assert body["status_url"] == f"/api/v1/tasks/{body['id']}/"
    assert response["Location"] == body["status_url"]

    status_response = client.get(body["status_url"])
    assert status_response.status_code == 200
    state = status_response.json()
    assert state["state"] == "SUCCESS"
    assert state["error"] is None
    assert state["result"]["orders"] == 4
    assert state["result"]["amount"] == "15.00"
    assert state["result"]["by_status"] == {"pending": 3, "cancelled": 1}


@pytest.mark.django_db
def test_task_state_of_someone_else_or_unknown_is_404():
    """A tarefa da ana é 404 para o bruno, como uma tarefa que não existe · no leak."""
    ana = CustomerFactory()
    bruno = CustomerFactory()
    status_url = client_for(ana.user).post("/api/v1/reports/orders/").json()["status_url"]

    response = client_for(bruno.user).get(status_url)
    assert response.status_code == 404
    assert response["Content-Type"].startswith("application/problem+json")

    unknown = client_for(ana.user).get("/api/v1/tasks/does-not-exist/")
    assert unknown.status_code == 404


@pytest.mark.django_db
def test_report_requires_authentication():
    anonymous = APIClient()
    assert anonymous.post("/api/v1/reports/orders/").status_code == 401
    assert anonymous.get("/api/v1/tasks/whatever/").status_code == 401


@pytest.mark.django_db
def test_gestor_report_covers_every_order_and_reads_any_task():
    """O gestor resume todas as encomendas e pode ler a tarefa de um cliente."""
    OrderFactory.create_batch(2)
    ana = CustomerFactory()
    OrderFactory(customer=ana)
    gestor = client_for(make_gestor())

    body = gestor.post("/api/v1/reports/orders/").json()
    assert gestor.get(body["status_url"]).json()["result"]["orders"] == 3

    ana_url = client_for(ana.user).post("/api/v1/reports/orders/").json()["status_url"]
    assert gestor.get(ana_url).status_code == 200


@pytest.mark.django_db
def test_task_state_exposes_progress_while_running():
    """Enquanto corre, o estado PROGRESS traz current/total · progress while running."""
    ana = CustomerFactory()
    client = client_for(ana.user)
    # Enfileira sem executar, para fixar o estado a meio · enqueue without running it
    with mock.patch.object(export_orders_report, "apply_async"):
        task_id = client.post("/api/v1/reports/orders/").json()["id"]
    export_orders_report.backend.store_result(task_id, {"current": 3, "total": 10}, "PROGRESS")

    state = client.get(f"/api/v1/tasks/{task_id}/").json()

    assert state["state"] == "PROGRESS"
    assert state["progress"] == {"current": 3, "total": 10}
    assert state["result"] is None
