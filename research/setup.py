"""Prepara todo o ambiente de medição num único comando · one-command research setup.

Executa pela ordem:
1. Instala/sincroniza dependências Python (incluindo grupo `research`).
2. Sobe PostgreSQL e Ollama (com o `OLLAMA_NUM_PARALLEL` fixado).
3. Descarrega o modelo no volume Ollama (idempotente) e confirma pré-carregamento em GPU.
4. Aplica migrações e carrega o seed determinístico (`--products 1000`).

Uso:
    python research/setup.py
    python research/setup.py --model llama3.2:1b --parallel 16 --products 1000
"""

from __future__ import annotations

import argparse
import os
import subprocess
import time
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
COMPOSE = ["docker", "compose", "-f", str(HERE / "compose.yaml")]


def sh(args: list[str], env: dict[str, str] | None = None, cwd: Path | None = None) -> None:
    print("$", " ".join(args), flush=True)
    subprocess.run(args, env=env, cwd=cwd, check=True)


def wait_for_ollama(timeout_s: int = 60) -> None:
    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        try:
            with urllib.request.urlopen("http://127.0.0.1:11434/api/tags", timeout=5) as resp:
                if resp.status == 200:
                    return
        except Exception:
            time.sleep(2)
    raise RuntimeError(f"Ollama não respondeu em {timeout_s}s")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("--model", default="llama3.2:1b")
    ap.add_argument("--parallel", default="16")
    ap.add_argument("--products", type=int, default=1000)
    ap.add_argument("--sync-workers", default="2")
    ap.add_argument("--sync-threads", default="4")
    ap.add_argument("--async-workers", default="2")
    args = ap.parse_args()

    env = {
        **os.environ,
        "LLM_MODEL": args.model,
        "OLLAMA_NUM_PARALLEL": str(args.parallel),
        "SYNC_WORKERS": str(args.sync_workers),
        "SYNC_THREADS": str(args.sync_threads),
        "ASYNC_WORKERS": str(args.async_workers),
    }

    # 1. Dependências Python (grupo research inclui uvicorn e matplotlib)
    sh(["uv", "sync", "--group", "research"], cwd=ROOT)

    # 2. Serviços base (PostgreSQL + Ollama na GPU)
    sh(COMPOSE + ["up", "-d", "--wait", "db"], env=env)
    sh(COMPOSE + ["up", "-d", "ollama"], env=env)
    wait_for_ollama()

    # 3. Modelo (idempotente) + pré-carregamento para confirmar GPU
    sh(COMPOSE + ["exec", "-T", "ollama", "ollama", "pull", args.model], env=env)

    # 4. Migrações e seed determinístico de produtos
    sh(
        COMPOSE
        + [
            "--profile",
            "sync",
            "run",
            "--rm",
            "--no-deps",
            "app-sync",
            "python",
            "manage.py",
            "migrate",
        ],
        env=env,
    )
    sh(
        COMPOSE
        + [
            "--profile",
            "sync",
            "run",
            "--rm",
            "--no-deps",
            "app-sync",
            "python",
            "manage.py",
            "seed",
            "--products",
            str(args.products),
        ],
        env=env,
    )

    print("\nAmbiente pronto! Próximo passo:")
    print(
        f"  python research/run.py --variants sync async --rates 2 5 8 10 12 15 20 "
        f"--reps 3 --model {args.model} --parallel {args.parallel} "
        f"--warmup 30s --duration 60s --tag final --results-dir final"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
