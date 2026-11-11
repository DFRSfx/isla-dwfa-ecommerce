"""Desenvolvimento local · local development."""

from .base import *  # noqa: F403
from .base import env

DEBUG = env("DEBUG", default=True)
ALLOWED_HOSTS = env.list("ALLOWED_HOSTS", default=["localhost", "127.0.0.1"])

# Email para a consola em dev · email to the console in dev
EMAIL_BACKEND = "django.core.mail.backends.console.EmailBackend"

# Em desenvolvimento, autorizar qualquer porta local (Vite em 5173, 5174, 5175, etc.)
# In dev, allow any localhost / 127.0.0.1 port so Vite port bumps never trigger CORS blocks
CORS_ALLOWED_ORIGIN_REGEXES = [
    r"^http://localhost:\d+$",
    r"^http://127\.0\.0\.1:\d+$",
]
