---
trigger: always_on
description: Diretrizes obrigatórias de avaliação e processo para a UC de DWFA (Prof. David Vaz)
---

# Diretrizes Obrigatórias DWFA (ISLA Gaia)

Ao desenvolver qualquer tarefa neste repositório, o agente deve seguir rigorosamente as regras definidas em `AGENTS.md`:

1. **Checklist Base (16 val):**
   - RFC 9457 em todos os erros.
   - JWT logout com blacklist.
   - Seed de dados idempotente sem IDs fixos (não quebrar sequências PostgreSQL).
   - Recursos individuais com regras de negócio reais (não apenas CRUD simples).
   - Bloquear alteração de campos relacionais críticos em `PATCH`/`PUT` (ex: `product` na `Review`, `code` no `Coupon`).
   - Controlo de acesso em 2 camadas: `get_queryset` (404 anti-IDOR) e `has_object_permission` (403).
   - Mínimo de 6 a 10 testes dedicados por recurso, cobrindo casos felizes, edge cases e tentativas de contorno.

2. **Mérito (4 val):**
   - Código limpo e original (além das fichas de aula).
   - Segurança avançada: CSP, Audit Log, `check --deploy`, concorrência com `select_for_update`.
   - Processo: tags git (`m1`, `m2`, `m3`), PRs, commits com autoria individual (ou `Co-authored-by:` se conjunto).
   - Zero erros em linters e type-checkers.

3. **Documentação e Assinaturas:**
   - `docs/m<N>.md` com tabela de contribuições.
   - Linha de assinatura obrigatória no fim de `docs/m<N>.md`: `*Assinado em DD/MM/AAAA por Dário Soares e Dinis Soares Paiva, confirmando a veracidade das contribuições e implementações acima descritas.*`
   - Declaração de IA detalhada no `README.md`.
   - Secção de recuperação de notas de marcos anteriores com links para commits/PRs em cada novo relatório.
