# Frontend SPA — ISLA DWFA E-Commerce (Ficha 04)

Aplicação Single Page Application (SPA) desenvolvida em **Vue 3** com **TypeScript**, **Vite**, **Vue Router** e **Pinia**, integrada com a REST API Django do projeto.

---

## 🛠️ Tecnologias Utilizadas

- **Framework:** Vue 3 (Composition API com `<script setup lang="ts">`)
- **Tipagem:** TypeScript (em modo `strict: true` e verificação estrita via `vue-tsc`)
- **Build Tool:** Vite
- **Gestão de Estado:** Pinia (Setup Stores com reatividade nativa)
- **Roteamento:** Vue Router com carregamento dinâmico (*lazy loading*) e Navigation Guards
- **Cliente API:** `openapi-fetch` com tipos gerados a partir do `schema.yaml` via `openapi-typescript`
- **Qualidade & Testes:** Vitest, `@vue/test-utils`, ESLint, Oxlint e Prettier
- **Design & Motion (M2):** tokens em `src/assets/tokens.css` (claro e escuro), Bodoni Moda + Hanken Grotesk self-hosted (`@fontsource-variable`), GSAP 3 + ScrollTrigger + SplitText e Lenis num chunk carregado de forma lazy

---

## 🚀 Como Correr

### 1. Pré-requisitos
Certifique-se de que a API Django está em execução (por omissão em `http://localhost:8000`):
```sh
# Na raiz do repositório
docker compose up -d
uv run python manage.py migrate
uv run python manage.py seed
uv run python manage.py runserver
```

### 2. Configurar o Frontend
Na pasta `frontend/`:
```sh
cd frontend

# Copiar variáveis de ambiente
cp .env.example .env

# Instalar dependências
npm install
```

### 3. Iniciar o Servidor de Desenvolvimento
```sh
npm run dev
```
Aceda à SPA em: [http://localhost:5173](http://localhost:5173)

---

## 🧪 Comandos de Verificação & Testes

```sh
# 1. Verificação de tipos TypeScript (zero erros)
npm run type-check

# 2. Análise estática de código e formatação
npm run lint

# 3. Execução da suite de testes unitários (Vitest)
npm run test:unit -- --run

# 4. Build de produção (gera artefactos em dist/)
npm run build
```

---

## 📂 Estrutura do Projeto

```text
frontend/
├── src/
│   ├── api/
│   │   ├── client.ts        # Cliente openapi-fetch com middleware Bearer e refresh
│   │   └── schema.d.ts      # Tipos TypeScript gerados do schema.yaml OpenAPI
│   ├── assets/              # tokens.css (design tokens), fonts.css (fontes self-hosted), main.css
│   ├── components/          # Componentes Vue (ClothingRailHero, ProductCard, CartDrawer, ...)
│   ├── composables/         # useFetch<T>, useDebounce<T>, useOverlay, useMotion (gsap.context)
│   ├── content/             # editorial.ts: texto de marca por preencher (placeholders [[...]])
│   ├── directives/          # v-reveal e v-parallax (ScrollTrigger, revertidos ao desmontar)
│   ├── router/              # Definição de rotas e beforeEach guard de autenticação
│   ├── stores/              # auth.ts (store Pinia com login, refresh e logout)
│   ├── tests/               # Testes unitários com Vitest
│   ├── types.ts             # Tipos e interfaces auxiliares
│   ├── utils/               # motion.ts (fachada leve), motionEngine.ts (GSAP + Lenis, lazy), pageMorph.ts
│   ├── App.vue              # Layout principal com barra de navegação responsiva
│   └── main.ts              # Ponto de entrada (Vue + Router + Pinia)
├── .env.example             # Exemplo de configuração de variáveis
└── vite.config.ts           # Configuração do Vite e aliases de importação
```

---

## 🎨 Design e Motion (M2)

- **Tokens:** cores, tipografia, espaçamento e easing vivem em `src/assets/tokens.css`; os componentes não usam hex soltos. O modo escuro segue `prefers-color-scheme`.
- **Texto de marca:** o que ainda não existe está em `src/content/editorial.ts` como `[[PLACEHOLDER]]` — substituir por conteúdo real, não inventar.
- **Motion:** `utils/motion.ts` não importa GSAP nem Lenis; o motor (`utils/motionEngine.ts`) chega por `import()` depois do primeiro render. Para animar num componente usa `useMotion(scope, setup)`; para reveals e parallax usa `v-reveal` / `v-parallax`. Tudo é revertido ao desmontar.
- **Onde há motion:** capa, catálogo e detalhe. Saco, checkout, login e encomendas só têm feedback de estado.
- **Acessibilidade:** `prefers-reduced-motion: reduce` desliga reveals, parallax, a abertura da capa, a transição card → detalhe e o scroll suave; o Lenis não corre em touch e pára enquanto um modal ou drawer está aberto.

As decisões (com a alternativa rejeitada) estão em [`docs/decisions.md`](../docs/decisions.md), secção M2.
