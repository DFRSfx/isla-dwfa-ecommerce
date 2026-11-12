# Ficha 04 — Perguntas de Reflexão

## 1. Segurança no Cliente vs. Servidor (Navigation Guard `beforeEach`)

**Pergunta:** *O guard `beforeEach` impede um utilizador sem sessão de ver `/orders`. Um utilizador curioso abre as DevTools e remove o guard (ou chama a API com `curl`). O que vê? Expliquem o que protege de facto os dados e porque é que o guard existe na mesma.*

**Resposta:**  
Se o utilizador remover o guard nas DevTools ou invocar a API diretamente via `curl`, o endpoint `/orders/` continua a responder invariavelmente `401 Unauthorized` e a tentativa de aceder a uma encomenda de outro cliente devolve `404 Not Found` (proteção anti-IDOR da API). O guard protege apenas o ecrã no cliente, não os dados: o frontend corre num ambiente não confiável e a autorização vive integralmente no backend Django (`IsAuthenticated` + `get_queryset`). O guard existe na mesma por razões de **UX**: poupa ao utilizador um ecrã de 401 que falharia de imediato e encaminha-o de forma fluida para o login preservando o destino em `?next=`.

---

## 2. Serialização de Moeda e Aritmética Financeira

**Pergunta:** *O `price` chega à SPA como string (`"9.90"`). Porque é que o DRF serializa `DecimalField` assim, o que corre mal se o converterem para `number` para somar o total de uma encomenda, e onde é que a aritmética de dinheiro deve viver?*

**Resposta:**  
O Django REST Framework serializa `DecimalField` como string para preservar a exatidão decimal e prevenir perdas de precisão causadas pela representação em vírgula flutuante binária (norma IEEE 754) nativa do JavaScript/JSON (ex.: `0.1 + 0.2 = 0.30000000000000004`). Se a SPA converter os preços para o tipo `number` e calcular o valor final da encomenda, acumulará erros de arredondamento críticos em transações financeiras. Toda a aritmética vinculativa de dinheiro (cálculo de subtotais, descontos de cupões, portes e liquidações) deve viver estritamente no **servidor**, utilizando tipos de precisão fixa (`Decimal` do Python e `numeric/decimal` do PostgreSQL). O valor computado no frontend destina-se unicamente a estimativa visual efémera na interface.
