# research/ — Django síncrono (WSGI) vs assíncrono (ASGI) com um LLM real

Trabalho de Investigação DWFA 2026/27 · Dário Soares, Dinis Paiva.

O endpoint `POST /api/v1/products/{id}/summary/` lê um produto e pede um resumo de uma frase
a um LLM real e pequeno, a correr localmente com Ollama na GPU. Comparamos a mesma vista em
modo síncrono (Gunicorn `gthread`) e assíncrono (Uvicorn).

> **Estado (2026-11-24): variante síncrona medida para o rascunho.** 18 execuções concluídas
> (`sync`, `OLLAMA_NUM_PARALLEL=4`, Gunicorn `5×8`, taxas `2, 5, 8, 10, 12, 15` ped./s, `N=3`,
> `20s` aquecimento + `60s` medição, seed `986747179`), `results/summary.csv` e figuras geradas.
> Falta a campanha final (piloto completo, variante assíncrona, `N=5`, `30s + 120s`).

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

## Correr uma variante (provisório)

```sh
# 0. Modelo (uma vez por volume)
export LLM_MODEL=<modelo pequeno escolhido no piloto>
docker compose -f research/compose.yaml up -d ollama
docker compose -f research/compose.yaml exec ollama ollama pull $LLM_MODEL
docker compose -f research/compose.yaml exec ollama ollama ps   # confirmar "100% GPU"

# 1. Variante síncrona
VARIANT=sync docker compose -f research/compose.yaml --profile sync up -d --build

# 2. Dados (uma vez por volume)
docker compose -f research/compose.yaml run --rm app-sync python manage.py migrate
docker compose -f research/compose.yaml run --rm app-sync python manage.py seed --products 1000

# 3. Carga: 5 pedidos/s, 30 s de aquecimento, 120 s de medição (k6 nas vCPUs 14-19)
docker compose -f research/compose.yaml --profile load run --rm -e RATE=5 -e LABEL=sync-r5-rep1 k6
# -> research/results/sync-r5-rep1.json

# 4. Desligar a app antes da outra variante (o Ollama pode ficar)
docker compose -f research/compose.yaml --profile sync down
```

Para a variante assíncrona: `VARIANT=async`, `--profile async`, `app-async`.

Os serviços têm vCPUs fixas (`cpuset` no `compose.yaml`): 2-3 app, 4-5 PostgreSQL, 6 Nginx,
8-13 Ollama, 14-19 k6. O WSL2 mostra 20 vCPUs iguais e não revela quais são núcleos P ou E,
por isso isto separa os serviços dentro da VM mas não fixa núcleos físicos.

## Matriz, CSV e figuras

```sh
# Linha de base: o LLM sozinho, sem Django (mesmo prompt)
docker compose -f research/compose.yaml --profile load run --rm -e LLM_MODEL=llama3.2:1b -e RATE=5 -e LABEL=piloto-llm-p4-r5 k6 run /scripts/llm.js

# Matriz do rascunho (18 execuções, ~35 min): ordem aleatória por repetição, seed em results/runs.csv
python research/run.py --variants sync --rates 2 5 8 10 12 15 --reps 3 --seed 986747179 --model llama3.2:1b --parallel 4 --warmup 20s --duration 60s --tag rasc --dry-run
python research/run.py --variants sync --rates 2 5 8 10 12 15 --reps 3 --seed 986747179 --model llama3.2:1b --parallel 4 --warmup 20s --duration 60s --tag rasc
# Para retomar após interrupção sem repetir execuções já concluídas: acrescentar --skip-existing

python research/collect.py                        # -> results/summary.csv (uma linha por execução)
uv run --group research python research/plot.py   # -> results/fig-debito.*, fig-p95.*
```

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
