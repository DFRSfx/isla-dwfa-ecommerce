"""Resumo de produto por LLM, partilhado pelas vistas síncrona e assíncrona.

PT: tudo o que não depende do modo (prompt, payload, leitura da resposta) vive aqui,
para as duas variantes do estudo (research/) só diferirem em `def` vs `async def`.
EN: everything that does not depend on the mode (prompt, payload, response parsing)
lives here, so the two study variants (research/) differ only in `def` vs `async def`.
"""

from django.conf import settings

PROMPT_TEMPLATE = (
    "Write a one-sentence summary for an online shop of this product.\n"
    "Name: {name}\nCategory: {category}\nPrice: {price} EUR\nDescription: {description}"
)


class UpstreamError(Exception):
    """O LLM respondeu com erro ou com um formato inesperado · bad LLM response."""


def build_payload(product):
    prompt = PROMPT_TEMPLATE.format(
        name=product.name,
        category=product.category.name,
        price=product.price,
        description=product.description,
    )
    return {
        "model": settings.LLM_MODEL,
        "messages": [{"role": "user", "content": prompt}],
        "max_tokens": 60,
        "temperature": 0,
        # Mesma semente nas duas variantes, para respostas comparáveis
        # Same seed in both variants, for comparable answers
        "seed": 42,
    }


def headers():
    if settings.LLM_API_KEY:
        return {"Authorization": f"Bearer {settings.LLM_API_KEY}"}
    return {}


def chat_url():
    return settings.LLM_BASE_URL.rstrip("/") + "/chat/completions"


def parse_summary(status_code, body):
    """Devolve (summary, model) ou levanta UpstreamError · returns (summary, model)."""
    if status_code != 200:
        raise UpstreamError(f"LLM returned HTTP {status_code}")
    try:
        return body["choices"][0]["message"]["content"].strip(), body.get("model", "")
    except (KeyError, IndexError, TypeError, AttributeError) as exc:
        raise UpstreamError("unexpected LLM response shape") from exc
