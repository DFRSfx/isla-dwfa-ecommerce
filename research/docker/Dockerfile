# Imagem do projeto Django para as duas variantes do estudo · Django image for both variants.
# A variante escolhe-se no compose (comando + SUMMARY_MODE) · the compose file picks the variant.
FROM python:3.13-slim

COPY --from=ghcr.io/astral-sh/uv:0.9 /uv /usr/local/bin/uv

ENV UV_PROJECT_ENVIRONMENT=/venv \
    PATH="/venv/bin:$PATH" \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-dev --group research --no-install-project
COPY . .

EXPOSE 8000
