# Regras e Critérios de Avaliação DWFA (ISLA Gaia)
# Unidade Curricular: Desenvolvimento Web Full-stack Avançado (DWFA) — 2026/27
# Docente: Prof. David Vaz

Este documento estabelece as diretrizes obrigatórias de engenharia, processo e documentação para todos os milestones (M1, M2, M3) deste projeto. Qualquer agente ou desenvolvedor que trabalhe neste repositório DEVE cumprir escrupulosamente estas regras.

---

## 1. Estrutura da Avaliação (Escala de 0 a 20)

A nota de cada milestone é calculada rigorosamente segundo a fórmula do docente:

$$\text{Nota Final} = (\text{Checklist} \times 16) + \text{Mérito (até 4)} \pm \text{Ajuste Individual (até } 2)$$

---

## 2. Checklist Base (Até 16 Valores)

A checklist divide-se em 3 parcelas fixas:
1. **Base Comum do Grupo (50%):**
   - Autenticação JWT com rotação e blacklist (`POST /api/v1/auth/logout/`).
   - Transações de base de dados estritas com bloqueio pessimista (`select_for_update`) na reserva de stock e pagamentos, prevenindo race conditions e devolvendo `409 Conflict`.
   - Erros padronizados sob a especificação **RFC 9457** (`application/problem+json`).
   - Seeds de dados sem IDs estáticos/hardcoded (utilizar `factory_boy` ou `get_or_create` dinâmico para não partir sequências PostgreSQL).
   - Migrações limpas e verificadas (`makemigrations --check --dry-run`).
   - CI no GitHub Actions a validar linter, testes e build.
   - Dockerfile e Docker Compose funcionais para backend, frontend e PostgreSQL.

2. **Recurso Específico de Cada Membro (35%):**
   - **NÃO PODE SER APENAS UM CRUD BÁSICO:** Deve implementar regras de negócio reais e complexas (ex: cupões com unicidade por cliente, decremento atómico, validade temporal, limites e associação a encomendas; avaliações com compra verificada e proteção contra duplicação).
   - **Imutabilidade em Updates (`PATCH` / `PUT`):** Campos críticos de associação e regras relacionais (ex.: `product` numa `Review`, `code` ou percentagem num `Coupon` já emitido) **DEVEM ser estritamente `read_only` na atualização**, impedindo qualquer contorno das regras de negócio.
   - **Controlo de Acesso em 2 Camadas:**
     - 1ª Camada: `get_queryset()` com filtro anti-enumeração IDOR (devolve `404 Not Found` em vez de expor existência).
     - 2ª Camada: `has_object_permission()` no serializer/permissão (devolve `403 Forbidden` quando o recurso pertence a outro utilizador).
   - **Suite de Testes Dedicada ao Recurso:**
     - Mínimo de 6 a 10 testes específicos por recurso.
     - Cobertura obrigatória de: caminho feliz, utilizador anónimo, cliente sem permissão, gestor, edge cases de limites e **tentativas intencionais de contorno** das regras de negócio (devem falhar com 400, 403 ou 409).

3. **Documentação Técnica (15%):**
   - Relatório do milestone em `docs/m<N>.md` (ex.: `docs/m1.md`, `docs/m2.md`).
   - Tabela de contribuições explícita identificando o recurso e tarefas de cada membro.
   - **ASSINATURA OBRIGATÓRIA NO FINAL DE `docs/m<N>.md`:**
     Deve conter exatamente uma linha de declaração formal com os nomes de todos os membros e a data:
     ```markdown
     *Assinado em DD/MM/AAAA por Dário Soares e Dinis Soares Paiva, confirmando a veracidade das contribuições e implementações acima descritas.*
     ```
   - **DECLARAÇÃO DE IA NO `README.md`:**
     Secção obrigatória detalhando: (1) ferramentas de IA utilizadas, (2) onde e em que ficheiros foram usadas, e (3) como o código gerado foi verificado e testado.
   - **SECÇÃO DE RECUPERAÇÃO DE NOTAS DE MARCOS ANTERIORES:**
     Em cada novo marco (ex.: no `docs/m2.md`), deve existir uma secção dedicada intitulada:
     `## Correções ao Milestone Anterior (M<N-1>)`
     Listando cada correção efetuada, a justificativa e os links diretos para os commits ou Pull Requests respetivos para eliminação de penalizações anteriores.

---

## 3. Mérito (Até 4 Valores — 4 Parcelas de 1 Valor)

Para alcançar notas entre 16 e 20 valores, o projeto deve destacar-se nas 4 parcelas de mérito:

1. **Trabalho Original (1.0 val):**
   - Arquitetura limpa que vai além do copiar/colar dos guiões de aula.
   - Modularidade de código, decoupling de lógica de negócio em services/selectors e tipagem rigorosa.

2. **Engenharia Além da Checklist (1.0 val):**
   - Cabeçalhos de segurança avançados: Content Security Policy (CSP) estrito via middleware.
   - Audit Log imutável com endpoint restrito para compliance e rastreio de ações críticas.
   - `python manage.py check --deploy` sem qualquer aviso de segurança.
   - Validação de schema OpenAPI diff no CI.
   - Testes de concorrência com execução simultânea em threads/processos.

3. **Processo de Engenharia de Software (1.0 val):**
   - **Tag Git do Marco:** Tag anotada (ex.: `m1`, `m2`, `m3`) criada e submetida ao remote (`git push origin --tags`).
   - **Pull Requests (PRs):** Funcionalidades desenvolvidas em branches e integradas na `main` através de PRs detalhados com descrição clara.
   - **Commits Individuais e Espaçados:** Commits frequentes, atómicos e distribuídos no tempo, realizados com a conta GitHub de cada autor (`DFRSfx` / `dinispaiva`).
   - **Pair Programming:** Caso um commit seja conjunto, é OBRIGATÓRIO incluir o trailer de co-autoria na mensagem de commit:
     ```git
     Co-authored-by: Nome <email@example.com>
     ```
   - **Documentação Fechada:** Relatório e assinaturas concluídos antes da deadline.

4. **Qualidade do Recurso (1.0 val):**
   - Zero defeitos encontrados em runtime ou testes.
   - Regra de negócio sofisticada e própria.
   - Zero alertas de linter (`ruff check .`, `ruff format --check .`, `npm run lint`).
   - TypeScript em modo estrito (zero `any`) no frontend.

---

## 4. Ajuste Individual (Até $\pm 2$ Valores)

- O docente analisa o histórico de commits do repositório para apurar a autoria real da base comum e da engenharia do projeto.
- Cada membro deve manter atividade contínua no seu perfil de Git para demonstrar o seu domínio e autoria no projeto.

---

## 5. Checklist Pré-Submissão de Qualquer Milestone

Antes de criar a tag do milestone, executar e verificar:
1. `uv run pytest` — 100% dos testes a passar.
2. `uv run ruff check .` e `uv run ruff format --check .` — Zero avisos.
3. `uv run python manage.py check --deploy --settings=config.settings.prod` — Zero falhas críticas.
4. `cd frontend && npm run type-check && npm run lint && npm run test:unit && npm run build` — Tudo verde.
5. `README.md` — Declaração de IA atualizada e detalhada.
6. `docs/m<N>.md` — Tabela de contribuições, secção de correções do marco anterior com links para commits/PRs, e linha formal de assinatura com nomes e data.
7. Tag Git criada (ex.: `git tag -a m2 -m "Milestone 2" && git push origin m2`).
