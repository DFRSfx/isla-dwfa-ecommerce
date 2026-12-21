"""Produção · production (Aula 08: deploy)."""

from .base import *  # noqa: F403
from .base import env

# SECRET_KEY vem do base.py via env("SECRET_KEY") sem valor por omissão: sem a variável,
# o arranque falha · SECRET_KEY comes from base.py via env("SECRET_KEY") with no default:
# without the variable, startup fails
DEBUG = False
ALLOWED_HOSTS = env.list("ALLOWED_HOSTS")

# HTTPS: ligado por omissão (o valor seguro). O compose.prod.yaml do M2 corre em
# http://localhost e desliga-o com HTTPS_ENABLED=False; num servidor real (M3) fica ligado.
# · HTTPS on by default (the safe value); compose.prod.yaml on http://localhost turns it
# off with HTTPS_ENABLED=False.
HTTPS_ENABLED = env.bool("HTTPS_ENABLED", default=True)

SECURE_SSL_REDIRECT = env.bool("SECURE_SSL_REDIRECT", default=HTTPS_ENABLED)
SESSION_COOKIE_SECURE = HTTPS_ENABLED
CSRF_COOKIE_SECURE = HTTPS_ENABLED
# HSTS só faz sentido sobre HTTPS · HSTS only means something over HTTPS
SECURE_HSTS_SECONDS = 60 * 60 * 24 * 30 if HTTPS_ENABLED else 0
SECURE_HSTS_INCLUDE_SUBDOMAINS = HTTPS_ENABLED
SECURE_HSTS_PRELOAD = HTTPS_ENABLED

# Email: SMTP por omissão (EMAIL_HOST, EMAIL_PORT... do Django). O M2 não tem servidor de
# email, por isso o .env.example escolhe a consola: o recibo aparece nos logs do worker.
EMAIL_BACKEND = env("EMAIL_BACKEND", default="django.core.mail.backends.smtp.EmailBackend")

# Cabeçalhos de segurança · security headers
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = "same-origin"
# O Nginx passa o esquema original · Nginx forwards the original scheme
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")

# Throttling atrás do Nginx (1 proxy reverso): sem NUM_PROXIES, todos os clientes
# partilhariam o mesmo IP interno ou poderiam forjar X-Forwarded-For.
REST_FRAMEWORK = {  # noqa: F405
    **REST_FRAMEWORK,  # noqa: F405
    "NUM_PROXIES": env.int("NUM_PROXIES", default=1),
}
