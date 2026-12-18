# research/ — Django síncrono (WSGI) vs assíncrono (ASGI) com um LLM real

Trabalho de Investigação DWFA 2026/27 · Dário Soares, Dinis Paiva.

O endpoint `POST /api/v1/products/{id}/summary/` lê um produto e pede um resumo de uma frase
a um LLM real e pequeno, a correr localmente com Ollama na GPU. Comparamos a mesma vista em
modo síncrono (Gunicorn `gthread`) e assíncrono (Uvicorn).

> **Estado (2026-12-18): scripts preparados para a campanha final.**
> - Adicionado `research/setup.py` (comando único de preparação).
> - Fixados `OLLAMA_NUM_PARALLEL=16`, Gunicorn `2×4` (`sync`) e Uvicorn `2` workers (`async`) após o piloto v3.
> - Criado [`docs/registo-ia.md`](../docs/registo-ia.md) citado na declaração de IA.
> - Pré-carregamento explícito do modelo na GPU (`preload_model`) ativo antes da matriz em `research/run.py`.
> - Resultados do rascunho preservados em `results/summary.csv`; campanha final será gravada em `results/final/`.

## O que está aqui

| Caminho | O quê |
|---|---|
| `../shop/summary.py` | Prompt, payload (`max_tokens` 60, `temperature` 0, `seed` 42) e leitura da resposta |
| `../shop/views_summary.py` | `summary_sync` (vista `def`) e `summary_async` (vista `async def`), mesmo cliente `httpx` |
| `../shop/tests/test_summary.py` | As duas variantes respondem igual (200, 404, 502, 504, 405) com um LLM falso |
| `k6/summary.js` | Carga `constant-arrival-rate`, aquecimento + medição, Trend `added_latency_ms` |
| `compose.yaml`, `docker/` | PostgreSQL, Ollama (GPU), app síncrona ou assíncrona, Nginx |

A URL serve uma variante por processo, escolhida por `SUMMARY_MODE` (`sync` ou `async`).
O cliente fala o formato de chat completions da OpenAI, que o Ollama expõe em `/v1`.

## Antes de correr (pede autorização: instala dependências e descarrega o modelo)

```sh
uv add httpx                              # usado pelas vistas (dependência principal)
uv add --group research uvicorn matplotlib  # só para o estudo (gunicorn já está no main)
uv run pytest shop/tests/test_summary.py
```

Ferramentas: Docker Desktop com WSL2 e GPU NVIDIA, k6 (ou a imagem `grafana/k6`).

## Preparação (um único comando)

```sh
python research/setup.py
```

O `research/setup.py` instala as dependências (`uv sync --group research`), sobe PostgreSQL e Ollama (`OLLAMA_NUM_PARALLEL=16`), descarrega `llama3.2:1b` no volume se ainda não existir, aplica migrações e carrega o seed determinístico (`--products 1000`).

Para confirmar que o modelo cabe em GPU antes da matriz:

```sh
docker compose -f research/compose.yaml exec ollama ollama ps   # confirmar "100% GPU"
```

## Matriz final (uma única sessão), CSV e figuras

```sh
# 1. Pré-visualizar a ordem aleatória (dry-run)
python research/run.py --variants sync async --rates 2 5 8 10 12 15 20 --reps 3 \
  --model llama3.2:1b --parallel 16 --sync-workers 2 --sync-threads 4 --async-workers 2 \
  --warmup 30s --duration 60s --tag final --results-dir final --dry-run

# 2. Correr a matriz completa numa só sessão (pré-carrega o modelo na GPU antes da 1.ª execução)
python research/run.py --variants sync async --rates 2 5 8 10 12 15 20 --reps 3 \
  --model llama3.2:1b --parallel 16 --sync-workers 2 --sync-threads 4 --async-workers 2 \
  --warmup 30s --duration 60s --tag final --results-dir final

# 3. Agregar resultados e gerar figuras em results/final/
python research/collect.py --results-dir final
uv run --group research python research/plot.py --results-dir final
```

Registo de utilização de IA generativa: [`docs/registo-ia.md`](../docs/registo-ia.md).

Cada execução grava em `results/`: o JSON do k6, `<label>.docker.csv` (`docker stats` por
segundo) e `<label>.gpu.csv` (`nvidia-smi` por segundo).

## Ambiente e tempo de execução (rascunho)

- **Máquina:** GIGABYTE AORUS 16X 9SG · Intel Core i7-13650HX (14 núcleos, 20 threads) · 31,7 GB RAM · NVIDIA RTX 4070 Laptop (8 GB) · Windows 11 + WSL2 (20 vCPUs, 15,5 GiB) · Docker Engine 29.8.2 (Docker Desktop).
- **Versões:** Python 3.13, Django 5.2.18, Gunicorn 27.0.1, Uvicorn 0.54.0, httpx 0.28.1, psycopg 3.3.6, Nginx 1.27.5, PostgreSQL 16.16, Ollama 0.40.16, k6 2.4.0.
- **Modelo:** `llama3.2:1b` (ID `baf6a787fdff`, 1,3 GB, 100 % GPU confirmado por `ollama ps`).
- **Duração:** cada execução de `20s + 60s` + `20s` de pausa demora ~1m40s a ~1m55s; a matriz de 18 execuções do rascunho demora cerca de **35 minutos** no total.

## Por fazer (campanha final)

- [x] Instalar dependências e correr os testes do endpoint (`11 passed`).
- [x] Confirmar GPU no Docker Desktop (`ollama ps` → `100% GPU`).
- [x] Piloto do LLM sozinho e medição da variante síncrona para o rascunho (`18/18` em `summary.csv` + figuras).
- [ ] Adicionar pedido explícito de pré-carregamento do modelo no `run.py` antes da matriz.
- [ ] Piloto completo: afinar workers/threads e escolher `OLLAMA_NUM_PARALLEL` alto.
- [ ] Correr matriz final (`sync` vs `async` + CSP async-capable, `N=5`, `30s + 120s`) numa única sessão contínua.
