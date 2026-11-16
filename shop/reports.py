"""Relatórios em segundo plano e estado das tarefas · background reports and task state.

PT: a vista só enfileira; o dono da tarefa fica na cache do Django (Redis /1), porque o
backend de resultados do Celery não sabe quem pediu o quê. Uma tarefa alheia ou
desconhecida dá 404, como uma encomenda alheia na Ficha 03.
EN: the view only enqueues; the task owner lives in the Django cache (Redis /1), since the
Celery result backend has no notion of who asked for what. Someone else's task, or an
unknown one, is a 404, like someone else's order in Ficha 03.
"""

from celery import uuid
from django.core.cache import cache
from rest_framework.exceptions import NotFound

from .models import Customer
from .permissions import is_gestor
from .tasks import export_orders_report

OWNER_TTL_SECONDS = 60 * 60


def _owner_key(task_id: str) -> str:
    return f"task:{task_id}:owner"


def enqueue_orders_report(user) -> str:
    """Enfileira o relatório do utilizador e devolve o id da tarefa · returns the task id."""
    if is_gestor(user):
        customer_id = None  # gestor: todas as encomendas · gestor: every order
    else:
        customer, _ = Customer.objects.get_or_create(user=user)
        customer_id = customer.pk

    # O id é escolhido antes de enfileirar, para o dono já estar na cache quando o worker
    # (ou um GET rápido) chegar · the id is picked before enqueueing so the owner is
    # already cached when the worker (or a fast GET) gets there
    task_id = uuid()
    cache.set(_owner_key(task_id), user.pk, OWNER_TTL_SECONDS)
    export_orders_report.apply_async(args=(user.pk, customer_id), task_id=task_id)
    return task_id


def task_status_for(user, task_id: str) -> dict:
    """Estado de uma tarefa do utilizador (ou de qualquer uma, para um gestor).

    State of one of the user's tasks (any task, for a gestor); raises ``NotFound`` for
    unknown tasks and for tasks owned by someone else, so existence is never leaked.
    """
    owner_id = cache.get(_owner_key(task_id))
    if owner_id is None or (owner_id != user.pk and not is_gestor(user)):
        raise NotFound("Task not found.")

    result = export_orders_report.AsyncResult(task_id)
    state = result.state
    info = result.info
    progress = None
    if state == "PROGRESS" and isinstance(info, dict):
        progress = {"current": info.get("current"), "total": info.get("total")}
    return {
        "id": task_id,
        "state": state,
        "progress": progress,
        "result": info if state == "SUCCESS" else None,
        "error": str(info) if state == "FAILURE" else None,
    }
