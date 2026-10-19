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

- **`read_only_fields` em `unit_price` (`OrderItemSerializer`) e `status` (`OrderSerializer`)** — garante que preços são fixados pelo catálogo e transições de estado ocorrem apenas via endpoint de ação `/pay/`; alternativa rejeitada: permitir escrita de valores sensíveis pelo cliente HTTP.
- **`PageNumberPagination` com `PAGE_SIZE = 20` como paginação padrão** — fornece a paginação numerada clássica e previsível ideal para frontends web e catálogo de produtos; alternativa rejeitada: endpoints sem paginação com risco de payload excessivo e consumo de memória.
- **Versionamento por caminho de URL (`/api/v1/`)** — explicita a versão de forma simples e legível em URLs, facilitando roteamento e testes na Browsable API; alternativa rejeitada: versionamento por cabeçalho `Accept` que dificulta a exploração manual no Swagger e navegador.
- **Impacto de queries na listagem de 20 encomendas**: sem `prefetch_related` ocorrem **22 queries** (1 contagem + 1 encomendas + 20 queries N+1 de itens); com `prefetch_related(Prefetch("items", ...))` o endpoint corre em apenas **3 queries**.

