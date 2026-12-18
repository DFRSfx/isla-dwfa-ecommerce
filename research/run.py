"""Corre a matriz de medição · runs the measurement matrix.

PT: para cada repetição, corre todas as combinações (variante × taxa) por uma ordem aleatória
(seed registada). Para cada execução: sobe a variante certa, corre o k6 no seu container e,
ao mesmo tempo, amostra `docker stats` e `nvidia-smi` de segundo a segundo. Tudo fica em
research/results/: o JSON do k6, os CSV das amostras e uma linha em runs.csv por execução.
Depois, `python research/collect.py` junta tudo em summary.csv.

EN: for each repetition, runs every (variant × rate) combination in a random order (seed
recorded). Each run brings up the right variant, runs k6 in its container and samples
`docker stats` and `nvidia-smi` every second. Everything lands in research/results/.

Só biblioteca padrão · stdlib only. Exemplo · example:

    python research/run.py --variants sync --rates 1 2 4 --reps 3 --model <modelo>

Pré-requisitos: Docker a correr, modelo já descarregado (ver README), dados com seed.
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import random
import re
import subprocess
import sys
import threading
import time
import urllib.request
from datetime import UTC, datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
COMPOSE = ["docker", "compose", "-f", str(HERE / "compose.yaml")]
RESULTS = HERE / "results"
PROJECT = "dwfa-research"
ANSI = re.compile(r"\x1b\[[0-9;]*[A-Za-z]")


def now() -> str:
    return datetime.now(UTC).isoformat(timespec="milliseconds")


def sh(args: list[str], env: dict[str, str], check: bool = True) -> subprocess.CompletedProcess:
    print("$", " ".join(args), flush=True)
    return subprocess.run(args, env=env, check=check)


class Sampler:
    """Corre um comando que imprime uma linha por amostra e grava-a com hora · timestamped lines."""

    def __init__(self, args: list[str], out: Path, parse):
        self.args, self.out, self.parse = args, out, parse
        self.proc: subprocess.Popen | None = None
        self.thread: threading.Thread | None = None

    def start(self) -> None:
        try:
            self.proc = subprocess.Popen(
                self.args, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True
            )
        except FileNotFoundError:
            print(f"aviso: {self.args[0]} não encontrado, sem amostras", file=sys.stderr)
            return
        self.thread = threading.Thread(target=self._loop, daemon=True)
        self.thread.start()

    def _loop(self) -> None:
        with self.out.open("w", newline="", encoding="utf-8") as fh:
            writer = None
            for line in self.proc.stdout:
                row = self.parse(ANSI.sub("", line).strip())
                if not row:
                    continue
                row = {"ts": now(), **row}
                if writer is None:
                    writer = csv.DictWriter(fh, fieldnames=list(row))
                    writer.writeheader()
                writer.writerow(row)
                fh.flush()

    def stop(self) -> None:
        if self.proc:
            self.proc.terminate()
            try:
                self.proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                self.proc.kill()
        if self.thread:
            self.thread.join(timeout=5)


def parse_docker(line: str) -> dict | None:
    if not line.startswith("{"):
        return None
    d = json.loads(line)
    if not d.get("Name", "").startswith(PROJECT):
        return None
    return {
        "container": d["Name"],
        "cpu_pct": d["CPUPerc"].rstrip("%"),
        "mem": d["MemUsage"].split("/")[0].strip(),
    }


GPU_FIELDS = "utilization.gpu,memory.used,temperature.gpu,clocks.sm,power.draw"


def parse_gpu(line: str) -> dict | None:
    parts = [p.strip() for p in line.split(",")]
    if len(parts) != 5:
        return None
    return dict(
        zip(
            ["gpu_util_pct", "gpu_mem_mib", "gpu_temp_c", "sm_clock_mhz", "power_w"],
            parts,
            strict=True,
        )
    )


def preload_model(model: str, timeout_s: int = 60) -> None:
    """Envia um pedido curto ao Ollama para garantir o modelo carregado na GPU antes da matriz."""
    url = "http://127.0.0.1:11434/v1/chat/completions"
    body = json.dumps(
        {
            "model": model,
            "messages": [{"role": "user", "content": "ok"}],
            "max_tokens": 1,
            "temperature": 0,
        }
    ).encode("utf-8")
    deadline = time.monotonic() + timeout_s
    last_err: Exception | None = None
    while time.monotonic() < deadline:
        try:
            req = urllib.request.Request(
                url, data=body, headers={"Content-Type": "application/json"}, method="POST"
            )
            with urllib.request.urlopen(req, timeout=30) as resp:
                if resp.status == 200:
                    print(f"modelo pré-carregado na GPU: {model}", flush=True)
                    return
        except Exception as exc:
            last_err = exc
            time.sleep(2)
    raise RuntimeError(f"falha ao pré-carregar {model} em {timeout_s}s: {last_err}")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument(
        "--variants", nargs="+", choices=["sync", "async", "async-csp"], default=["sync"]
    )
    ap.add_argument("--rates", nargs="+", type=int, required=True, help="pedidos/s oferecidos")
    ap.add_argument("--reps", type=int, default=3)
    ap.add_argument("--seed", type=int, default=None, help="seed da ordem (default: aleatória)")
    ap.add_argument("--model", default=os.environ.get("LLM_MODEL"))
    ap.add_argument("--parallel", default=os.environ.get("OLLAMA_NUM_PARALLEL", "16"))
    ap.add_argument("--sync-workers", default=os.environ.get("SYNC_WORKERS", "2"))
    ap.add_argument("--sync-threads", default=os.environ.get("SYNC_THREADS", "4"))
    ap.add_argument("--async-workers", default=os.environ.get("ASYNC_WORKERS", "2"))
    ap.add_argument("--warmup", default="30s")
    ap.add_argument("--duration", default="120s")
    ap.add_argument("--tag", default="", help="prefixo dos rótulos, ex. piloto")
    ap.add_argument("--results-dir", default="", help="subpasta dentro de research/results/")
    ap.add_argument("--skip-existing", action="store_true", help="salta execuções já concluídas")
    ap.add_argument("--dry-run", action="store_true", help="só mostra a ordem")
    a = ap.parse_args()
    if not a.model:
        ap.error("falta --model (ou LLM_MODEL)")

    seed = a.seed if a.seed is not None else random.SystemRandom().randrange(1, 10**9)
    rng = random.Random(seed)
    plan = []
    for rep in range(1, a.reps + 1):
        cells = [(v, r) for v in a.variants for r in a.rates]
        rng.shuffle(cells)
        plan += [(rep, v, r) for v, r in cells]
    print(f"seed={seed}  execuções={len(plan)}")
    for rep, v, r in plan:
        print(f"  rep{rep} {v} {r}/s")
    if a.dry_run:
        return 0

    out_dir = RESULTS / a.results_dir if a.results_dir else RESULTS
    out_dir.mkdir(parents=True, exist_ok=True)
    container_results = f"/results/{a.results_dir}" if a.results_dir else "/results"
    env = {
        **os.environ,
        "LLM_MODEL": a.model,
        "OLLAMA_NUM_PARALLEL": str(a.parallel),
        "SYNC_WORKERS": str(a.sync_workers),
        "SYNC_THREADS": str(a.sync_threads),
        "ASYNC_WORKERS": str(a.async_workers),
    }

    # Ollama com o paralelismo pedido (recria o container se mudou) + pré-carregamento na GPU
    sh(COMPOSE + ["up", "-d", "db", "ollama"], env)
    preload_model(a.model)

    # Primeiro id de produto (o seed não começa necessariamente em 1)
    first_id = subprocess.run(
        COMPOSE
        + [
            "exec",
            "-T",
            "db",
            "psql",
            "-U",
            "dwfa",
            "-d",
            "dwfa",
            "-tAc",
            "select min(id) from shop_product where is_active",
        ],
        env=env,
        capture_output=True,
        text=True,
        check=True,
    ).stdout.strip()
    print(f"FIRST_ID={first_id}")

    runs_csv = out_dir / "runs.csv"
    new_file = not runs_csv.exists()
    current = None
    with runs_csv.open("a", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        if new_file:
            w.writerow(
                [
                    "label",
                    "variant",
                    "rate",
                    "rep",
                    "order_seed",
                    "ollama_num_parallel",
                    "sync_workers",
                    "sync_threads",
                    "async_workers",
                    "model",
                    "warmup",
                    "duration",
                    "k6_start",
                    "k6_end",
                    "exit_code",
                ]
            )
        for rep, variant, rate in plan:
            label = "-".join(
                x for x in [a.tag, variant, f"p{a.parallel}", f"r{rate}", f"rep{rep}"] if x
            )
            if a.skip_existing and (out_dir / f"{label}.json").exists():
                print(f"skip (já existe): {label}", flush=True)
                continue
            if variant != current:
                # Uma variante de cada vez · one variant at a time
                for other in ("sync", "async", "async-csp"):
                    sh(
                        COMPOSE + ["--profile", other, "stop", f"app-{other}", "nginx"],
                        env,
                        check=False,
                    )
                venv = {**env, "VARIANT": variant}
                sh(
                    COMPOSE
                    + [
                        "--profile",
                        variant,
                        "up",
                        "-d",
                        "--build",
                        "--force-recreate",
                        f"app-{variant}",
                        "nginx",
                    ],
                    venv,
                )
                time.sleep(5)
                current = variant
            stats = Sampler(
                ["docker", "stats", "--format", "{{json .}}"],
                out_dir / f"{label}.docker.csv",
                parse_docker,
            )
            gpu = Sampler(
                [
                    "nvidia-smi",
                    f"--query-gpu={GPU_FIELDS}",
                    "--format=csv,noheader,nounits",
                    "-l",
                    "1",
                ],
                out_dir / f"{label}.gpu.csv",
                parse_gpu,
            )
            stats.start()
            gpu.start()
            start = now()
            proc = sh(
                COMPOSE
                + [
                    "--profile",
                    "load",
                    "run",
                    "--rm",
                    "-e",
                    f"RATE={rate}",
                    "-e",
                    f"LABEL={label}",
                    "-e",
                    f"RESULTS_DIR={container_results}",
                    "-e",
                    f"WARMUP={a.warmup}",
                    "-e",
                    f"DURATION={a.duration}",
                    "-e",
                    f"FIRST_ID={first_id}",
                    "k6",
                ],
                {**env, "VARIANT": variant},
                check=False,
            )
            end = now()
            stats.stop()
            gpu.stop()
            w.writerow(
                [
                    label,
                    variant,
                    rate,
                    rep,
                    seed,
                    a.parallel,
                    env["SYNC_WORKERS"],
                    env["SYNC_THREADS"],
                    env["ASYNC_WORKERS"],
                    a.model,
                    a.warmup,
                    a.duration,
                    start,
                    end,
                    proc.returncode,
                ]
            )
            fh.flush()
            time.sleep(20)  # deixa o LLM esvaziar a fila · let the LLM drain its queue
    print("feito; agora: python research/collect.py")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
