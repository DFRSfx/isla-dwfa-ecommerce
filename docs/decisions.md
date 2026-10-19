# Decisões · Decisions

PT: uma linha por decisão — o quê, porquê, alternativa rejeitada. Cresce ficha a ficha; o M1/M2/M3 avaliam este ficheiro.
EN: one line per decision — what, why, rejected alternative. Grows ficha by ficha; M1/M2/M3 grade this file.

## Esqueleto · Skeleton

- **`AUTH_USER_MODEL = "accounts.User"` desde o dia zero** — trocar depois da primeira migração obriga a reescrever o histórico; um `AbstractUser` vazio não custa nada. · Declared on day zero; swapping later means rewriting migration history; an empty `AbstractUser` is free.
- **Settings por ambiente (`base/dev/test/prod`) com `django-environ`** — o mesmo código em todos os ambientes, só as variáveis mudam (12-factor); segredos fora do git. · Same code everywhere, only env vars change; secrets stay out of git.
- **`/api/health/` devolve 503, não 500, com a base de dados em baixo** — é o código que um load balancer lê como "tira esta instância de rotação". · 503 is what a load balancer reads as "take this instance out of rotation".

## Ficha 02 — modelos · models

- **`on_delete=models.PROTECT` em `Product.category` e `Order.customer`** — protege o histórico financeiro e relacional contra eliminações acidentais em cascata; alternativa rejeitada: `CASCADE` que apagaria produtos e encomendas históricas.
- **`UniqueConstraint(fields=["order", "product"])` em `OrderItem`** — garante ao nível do motor relacional que uma encomenda não tem linhas duplicadas para o mesmo produto; alternativa rejeitada: validar apenas na aplicação, sujeita a concorrência e escritas diretas.
- **`JSONField` em `Payment.metadata` (sim)** — armazena payloads e metadados dinâmicos e heterogéneos de gateways de pagamento (Stripe, MB Way); alternativa rejeitada: esquema rígido em tabelas próprias para cada PSP com migrações constantes.

## Ficha 02 — API

<!-- -->
