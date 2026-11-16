"""App Celery do projeto · the project's Celery app.

PT: lê a configuração do Django (prefixo `CELERY_`) e descobre `tasks.py` em cada app.
Arrancar o worker: `uv run celery -A config worker -l info` (no Windows, `--pool=solo`).
EN: reads Django settings (`CELERY_` prefix) and discovers `tasks.py` in every app.
Start the worker: `uv run celery -A config worker -l info` (on Windows, `--pool=solo`).
"""

import os

from celery import Celery

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.dev")

app = Celery("config")
app.config_from_object("django.conf:settings", namespace="CELERY")
app.autodiscover_tasks()
