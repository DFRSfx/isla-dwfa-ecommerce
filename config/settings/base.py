"""Settings partilhados por todos os ambientes · settings shared by every environment.

PT: tudo o que é igual em dev, test e prod vive aqui; o que muda vem do ambiente
(`.env`, nunca no git). EN: everything identical across dev, test and prod lives
here; whatever differs comes from the environment (`.env`, never in git).
"""

from datetime import timedelta
from pathlib import Path

import environ

BASE_DIR = Path(__file__).resolve().parent.parent.parent

env = environ.Env(DEBUG=(bool, False))
environ.Env.read_env(BASE_DIR / ".env")

SECRET_KEY = env("SECRET_KEY")  # sem valor por omissão · no default
# Chaves antigas ainda aceites ao verificar assinaturas: rodar a SECRET_KEY sem fazer
# logout a toda a gente · old keys still accepted when verifying: rotate without logging
# everyone out
SECRET_KEY_FALLBACKS = env.list("SECRET_KEY_FALLBACKS", default=[])
DEBUG = env("DEBUG")
ALLOWED_HOSTS = env.list("ALLOWED_HOSTS", default=[])

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    # apps de terceiros · third party apps
    "django_prometheus",
    "rest_framework",
    "django_filters",
    "drf_spectacular",
    "rest_framework_simplejwt.token_blacklist",
    "corsheaders",
    # apps do projeto · project apps
    "accounts",
    "core",
    "shop",
]

MIDDLEWARE = [
    "django_prometheus.middleware.PrometheusBeforeMiddleware",
    # CORS primeiro: tem de responder aos preflight antes de qualquer outro middleware
    # CORS first: it must answer preflights before any other middleware
    "corsheaders.middleware.CorsMiddleware",
    "django.middleware.security.SecurityMiddleware",
    "core.middleware.ContentSecurityPolicyMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "core.middleware.RequestLogMiddleware",
    "django_prometheus.middleware.PrometheusAfterMiddleware",
]

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"

DATABASES = {"default": env.db("DATABASE_URL")}

# Modelo de utilizador próprio desde o primeiro dia · custom user model from day one
AUTH_USER_MODEL = "accounts.User"

# Argon2 primeiro (novos hashes); PBKDF2 segundo para os hashes existentes continuarem
# válidos, migrados no próximo login · Argon2 first (new hashes); PBKDF2 second so existing
# hashes keep working and are upgraded on next login
PASSWORD_HASHERS = [
    "django.contrib.auth.hashers.Argon2PasswordHasher",
    "django.contrib.auth.hashers.PBKDF2PasswordHasher",
]

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {
        "NAME": "django.contrib.auth.password_validation.MinimumLengthValidator",
        "OPTIONS": {"min_length": 12},
    },
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LANGUAGE_CODE = "en-us"
TIME_ZONE = "Europe/Lisbon"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"

# Ficheiros enviados (imagens de produto); em dev servidos pelo Django (config/urls.py),
# em produção pelo proxy/CDN · uploaded files (product images); served by Django in dev
# (config/urls.py), by the proxy/CDN in production
MEDIA_URL = "media/"
MEDIA_ROOT = env.path("MEDIA_ROOT", default=BASE_DIR / "media")

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

REST_FRAMEWORK = {
    # JWT para a SPA; sessão mantém o admin e a Browsable API · JWT for the SPA; session
    # keeps the admin and the Browsable API working
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "rest_framework_simplejwt.authentication.JWTAuthentication",
        "rest_framework.authentication.SessionAuthentication",
    ],
    # Fechado por omissão; cada vista que abre di-lo explicitamente · closed by default;
    # every view that opens up says so explicitly
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.IsAuthenticated"],
    "DEFAULT_THROTTLE_CLASSES": [
        "rest_framework.throttling.AnonRateThrottle",
        "rest_framework.throttling.UserRateThrottle",
    ],
    # "auth" só no login (ScopedRateThrottle na vista) · "auth" only on the login view
    "DEFAULT_THROTTLE_RATES": {"anon": "100/hour", "user": "1000/hour", "auth": "10/minute"},
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
    "DEFAULT_PAGINATION_CLASS": "rest_framework.pagination.PageNumberPagination",
    "PAGE_SIZE": 20,
    "DEFAULT_FILTER_BACKENDS": [
        "django_filters.rest_framework.DjangoFilterBackend",
        "rest_framework.filters.SearchFilter",
        "rest_framework.filters.OrderingFilter",
    ],
    "EXCEPTION_HANDLER": "core.exceptions.problem_details_exception_handler",
}

SPECTACULAR_SETTINGS = {
    "TITLE": "ISLA DWFA E-Commerce API",
    "DESCRIPTION": "E-Commerce REST API - DWFA 2026/27 (ISLA Gaia)",
    "VERSION": "1.0.0",
    "SERVE_INCLUDE_SCHEMA": False,
    # Tipos de pedido separados (CouponRequest, OrderRequest…): sem isto o corpo de um POST
    # exigia os campos só de leitura (id, times_used…) e o cliente tipado da SPA não compilava.
    "COMPONENT_SPLIT_REQUEST": True,
    # O corpo de erro RFC 9457 que core/exceptions.py devolve em todos os 4xx/5xx. Declarado
    # aqui para a SPA ter o tipo gerado (components['schemas']['Problem']) e não um à mão.
    "APPEND_COMPONENTS": {
        "schemas": {
            "Problem": {
                "type": "object",
                "description": "RFC 9457 Problem Details (application/problem+json). "
                "Os erros de validação repetem cada campo com a lista de mensagens.",
                "properties": {
                    "type": {"type": "string"},
                    "title": {"type": "string"},
                    "status": {"type": "integer"},
                    "detail": {"type": "string"},
                    "instance": {"type": "string", "nullable": True},
                    "invalid_params": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "properties": {
                                "name": {"type": "string"},
                                "reason": {"type": "string"},
                            },
                            "required": ["name", "reason"],
                        },
                    },
                },
                "additionalProperties": True,
            }
        }
    },
}

SIMPLE_JWT = {
    "ACCESS_TOKEN_LIFETIME": timedelta(minutes=30),
    "REFRESH_TOKEN_LIFETIME": timedelta(days=1),
    "ROTATE_REFRESH_TOKENS": True,
    "BLACKLIST_AFTER_ROTATION": True,
    "UPDATE_LAST_LOGIN": True,
}

# Só as origens da SPA em desenvolvimento; nunca CORS_ALLOW_ALL_ORIGINS fora de dev
# Only the SPA origins in dev; never CORS_ALLOW_ALL_ORIGINS outside dev
CORS_ALLOWED_ORIGINS = env.list(
    "CORS_ALLOWED_ORIGINS",
    default=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:5174",
        "http://127.0.0.1:5174",
        "http://localhost:3000",
        "http://127.0.0.1:3000",
    ],
)
CORS_URLS_REGEX = r"^/api/.*$"

# Redis (Ficha 05): /0 broker e resultados do Celery, /1 cache do Django
# Redis (Ficha 05): /0 Celery broker and results, /1 Django cache
REDIS_URL = env("REDIS_URL", default="redis://localhost:6379")

CELERY_BROKER_URL = f"{REDIS_URL}/0"
CELERY_RESULT_BACKEND = f"{REDIS_URL}/0"
# Confirmar a mensagem só depois de a tarefa acabar: se o worker morrer a meio, o broker
# volta a entregá-la (pelo menos uma vez, por isso as tarefas são idempotentes)
# Ack only after the task finishes: if the worker dies mid-task the broker redelivers it
# (at least once, so tasks are idempotent)
CELERY_TASK_ACKS_LATE = True
CELERY_TASK_TRACK_STARTED = True
CELERY_RESULT_EXPIRES = 60 * 60  # o estado de um relatório vive 1 h · report state lives 1 h

CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.redis.RedisCache",
        "LOCATION": f"{REDIS_URL}/1",
    }
}

DEFAULT_FROM_EMAIL = env("DEFAULT_FROM_EMAIL", default="loja@dwfa.local")

# Pausa por encomenda no relatório (simula trabalho a sério; 0 nos testes)
# Per-order pause in the report (stands in for real work; 0 in tests)
REPORT_STEP_SECONDS = env.float("REPORT_STEP_SECONDS", default=0.2)

# Logging estruturado (Ficha 06): JSON por omissão (LOG_JSON=true); em dev pode ser texto legível.
LOG_JSON = env.bool("LOG_JSON", default=True)
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "json": {"()": "core.logs.JsonFormatter"},
        "text": {"format": "[%(levelname)s] %(name)s: %(message)s"},
    },
    "handlers": {
        "console": {
            "class": "logging.StreamHandler",
            "formatter": "json" if LOG_JSON else "text",
        },
    },
    "root": {
        "handlers": ["console"],
        "level": env("LOG_LEVEL", default="INFO"),
    },
}

# Content Security Policy (CSP - Ficha 03 Opcional)
CONTENT_SECURITY_POLICY = env(
    "CONTENT_SECURITY_POLICY",
    default=(
        "default-src 'self'; "
        "script-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net; "
        "style-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net; "
        "img-src 'self' data: https:; "
        "font-src 'self' data: https://cdn.jsdelivr.net; "
        "object-src 'none'; "
        "frame-ancestors 'none';"
    ),
)
