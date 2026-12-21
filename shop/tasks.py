"""Tarefas Celery da loja · the shop's Celery tasks (Ficha 05).

PT: as tarefas recebem ids, nunca objetos (o objeto serializado no broker fica velho), e
são idempotentes porque o broker entrega cada mensagem pelo menos uma vez.
EN: tasks take ids, never objects (an object serialized into the broker goes stale), and
are idempotent because the broker delivers each message at least once.
"""

import time
from collections import Counter
from decimal import Decimal
from smtplib import SMTPException

from celery import shared_task
from django.conf import settings
from django.core.mail import send_mail
from django.db import transaction
from django.db.models import DecimalField, F, Sum
from django.db.models.functions import Coalesce
from django.utils import timezone

from .models import Order, Payment, PaymentStatus

ALREADY_SENT = "already-sent"
SENT = "sent"
NO_PAYMENT = "no-payment"


@shared_task(
    autoretry_for=(SMTPException, ConnectionError, TimeoutError),
    retry_backoff=True,
    max_retries=3,
)
def send_order_receipt(order_id: int) -> str:
    """Envia o recibo de uma encomenda paga, no máximo uma vez com sucesso.

    Sends the receipt of a paid order, at most once successfully: the payment row is
    locked, an already-filled ``receipt_sent_at`` returns early, and the timestamp is
    written in the same transaction that sent the email.
    """
    with transaction.atomic():
        payment = (
            Payment.objects.select_for_update()
            .select_related("order__customer__user")
            .filter(order_id=order_id, status=PaymentStatus.COMPLETED)
            .first()
        )
        if payment is None:
            return NO_PAYMENT
        if payment.receipt_sent_at is not None:
            return ALREADY_SENT

        user = payment.order.customer.user
        send_mail(
            subject=f"Recibo da encomenda #{order_id}",
            message=(
                f"Olá {user.get_username()},\n\n"
                f"Recebemos o pagamento da encomenda #{order_id}: {payment.amount} €.\n"
                "Obrigado pela compra."
            ),
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[user.email] if user.email else [],
        )
        payment.receipt_sent_at = timezone.now()
        payment.save(update_fields=["receipt_sent_at"])
    return SENT


@shared_task(bind=True)
def export_orders_report(self, user_id: int, customer_id: int | None) -> dict:
    """Resume as encomendas de um cliente (todas, se ``customer_id`` for None: gestor).

    Summarises one customer's orders (all of them when ``customer_id`` is None: gestor),
    publishing ``PROGRESS`` with ``current``/``total`` after each order.
    """
    orders_qs = Order.objects.order_by("pk")
    if customer_id is not None:
        orders_qs = orders_qs.filter(customer_id=customer_id)

    total = orders_qs.count()
    # Evita materializar dezenas de milhares de linhas em RAM e só aplica sleep de demo
    # em conjuntos pequenos (ex.: cliente com ~10 encomendas); para gestores com 50k+,
    # reporta progresso em ~100 passos sem travar o worker por horas.
    annotated = orders_qs.annotate(
        total=Coalesce(
            Sum(F("items__quantity") * F("items__unit_price")),
            Decimal("0.00"),
            output_field=DecimalField(max_digits=10, decimal_places=2),
        )
    ).values("status", "total")

    progress_step = 1 if total <= 100 else max(1, total // 100)
    use_sleep = bool(settings.REPORT_STEP_SECONDS) and total <= 50

    amount = Decimal("0.00")
    by_status: Counter[str] = Counter()
    for i, order in enumerate(annotated.iterator(chunk_size=500), start=1):
        amount += order["total"]
        by_status[order["status"]] += 1
        if use_sleep:
            time.sleep(settings.REPORT_STEP_SECONDS)
        if i % progress_step == 0 or i == total:
            self.update_state(state="PROGRESS", meta={"current": i, "total": total})

    return {
        "user_id": user_id,
        "orders": total,
        "amount": str(amount),
        "by_status": dict(by_status),
    }
