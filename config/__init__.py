# A app Celery carrega com o Django, para o `@shared_task` usar esta configuração
# The Celery app loads with Django so `@shared_task` binds to this configuration
from .celery import app as celery_app

__all__ = ("celery_app",)
