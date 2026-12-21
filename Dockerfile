# Backend Django · imagem multi-stage (M2 · ponto 8)
#
# builder: instala as dependências de produção com uv num virtualenv (/app/.venv).
# runtime: só o Python, o venv e o código; corre como utilizador sem privilégios,
#          servido pelo Gunicorn. O Nginx (frontend/Dockerfile) fica à frente.

# ---------- builder ----------
FROM python:3.13-slim AS builder

COPY --from=ghcr.io/astral-sh/uv:0.13.0 /uv /usr/local/bin/uv

ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never \
    UV_PROJECT_ENVIRONMENT=/app/.venv

WORKDIR /app

# Dependências primeiro: esta camada só se refaz quando o lockfile muda.
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project

COPY . .
RUN uv sync --frozen --no-dev

# ---------- runtime ----------
FROM python:3.13-slim AS runtime

ENV PATH="/app/.venv/bin:$PATH" \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    DJANGO_SETTINGS_MODULE=config.settings.prod \
    PROMETHEUS_MULTIPROC_DIR=/tmp/prometheus_multiproc

RUN useradd --system --uid 1000 --home /app app

WORKDIR /app
COPY --from=builder --chown=app:app /app /app

# /app é do utilizador da app (o Gunicorn escreve lá o socket de controlo), e os pontos de
# montagem dos volumes partilhados com o Nginx (static e media) já têm o dono certo: um
# volume novo herda a permissão da pasta da imagem.
RUN mkdir -p /app/staticfiles /app/media /tmp/prometheus_multiproc && chown app:app /app /app/staticfiles /app/media /tmp/prometheus_multiproc

USER app
EXPOSE 8000

# Chamado com sh: não depende do bit de execução, que se perde em clones no Windows.
ENTRYPOINT ["sh", "/app/docker/entrypoint.sh"]
CMD ["gunicorn", "config.wsgi:application", "--bind", "0.0.0.0:8000", "--workers", "3", "--access-logfile", "-"]
