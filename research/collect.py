"""Junta os resultados num CSV · gathers the results into one CSV.

PT: lê research/results/runs.csv, o JSON do k6 de cada execução e as amostras de
`docker stats` e `nvidia-smi`, e escreve research/results/summary.csv com uma linha por
execução. Só entram as métricas do cenário "measure" (o aquecimento fica de fora).
EN: one row per run in research/results/summary.csv; only the "measure" scenario counts.

    python research/collect.py
"""

from __future__ import annotations

import argparse
import csv
import json
import re
from datetime import datetime, timedelta
from pathlib import Path

RESULTS = Path(__file__).resolve().parent / "results"
UNITS = {"B": 1, "KiB": 2**10, "MiB": 2**20, "GiB": 2**30, "kB": 1e3, "MB": 1e6, "GB": 1e9}


def seconds(text: str) -> float:
    m = re.fullmatch(r"(\d+(?:\.\d+)?)(ms|s|m)", text)
    if not m:
        raise ValueError(f"duração inesperada: {text}")
    return float(m[1]) * {"ms": 0.001, "s": 1, "m": 60}[m[2]]


def mib(text: str) -> float:
    m = re.fullmatch(r"([\d.]+)\s*([A-Za-z]+)", text)
    return float(m[1]) * UNITS.get(m[2], 1) / 2**20 if m else float("nan")


def metric(metrics: dict, name: str, stat: str, default=0.0):
    return metrics.get(name, {}).get("values", {}).get(stat, default)


def window(row: dict) -> tuple[datetime, datetime]:
    """Janela do cenário measure, a partir da hora de arranque do k6 · measure window."""
    start = datetime.fromisoformat(row["k6_start"]) + timedelta(seconds=seconds(row["warmup"]))
    return start, start + timedelta(seconds=seconds(row["duration"]))


def docker_stats(results_dir: Path, label: str, t0: datetime, t1: datetime) -> dict:
    path = results_dir / f"{label}.docker.csv"
    out: dict = {}
    if not path.exists():
        return out
    per: dict[str, list[tuple[float, float]]] = {}
    with path.open(encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            ts = datetime.fromisoformat(r["ts"])
            if t0 <= ts <= t1:
                if r["cpu_pct"] in ("", "--"):
                    continue
                per.setdefault(r["container"], []).append((float(r["cpu_pct"]), mib(r["mem"])))
    for name, samples in per.items():
        svc = re.sub(r"^dwfa-research-|-\d+$", "", name)  # ex. app-sync, ollama, db
        if svc.startswith("k6-run-"):
            svc = "k6"
        cpu = [c for c, _ in samples]
        out[f"{svc}_cpu_pct_mean"] = sum(cpu) / len(cpu)
        out[f"{svc}_mem_mib_max"] = max(m for _, m in samples)
    return out


def gpu_stats(results_dir: Path, label: str, t0: datetime, t1: datetime) -> dict:
    path = results_dir / f"{label}.gpu.csv"
    if not path.exists():
        return {}
    rows = []
    with path.open(encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            if t0 <= datetime.fromisoformat(r["ts"]) <= t1:
                rows.append(r)
    if not rows:
        return {}

    def mean(k):
        vals = [float(r[k]) for r in rows if r[k] not in ("", "[N/A]")]
        return sum(vals) / len(vals) if vals else float("nan")

    return {
        "gpu_util_pct_mean": mean("gpu_util_pct"),
        "gpu_mem_mib_max": max(float(r["gpu_mem_mib"]) for r in rows),
        "gpu_temp_c_max": max(float(r["gpu_temp_c"]) for r in rows),
        "gpu_sm_clock_mhz_mean": mean("sm_clock_mhz"),
    }


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--results-dir", default="", help="subpasta dentro de research/results/")
    a = ap.parse_args()
    results_dir = RESULTS / a.results_dir if a.results_dir else RESULTS
    runs_csv = results_dir / "runs.csv"
    if not runs_csv.exists():
        print("sem runs.csv: correr research/run.py primeiro")
        return 1
    rows = []
    with runs_csv.open(encoding="utf-8") as fh:
        for run in csv.DictReader(fh):
            k6_json = results_dir / f"{run['label']}.json"
            if not k6_json.exists():
                print(f"aviso: falta {k6_json.name}")
                continue
            m = json.loads(k6_json.read_text(encoding="utf-8"))["metrics"]
            dur = seconds(run["duration"])
            offered = int(run["rate"]) * dur
            started = metric(m, "iterations{scenario:measure}", "count")
            dropped = metric(m, "dropped_iterations{scenario:measure}", "count")
            ok = metric(m, "completed_ok", "count")
            errors = metric(m, "http_errors", "count")
            timeouts = metric(m, "client_timeouts", "count")
            invalid = metric(m, "invalid_body", "count")
            failed = errors + timeouts + invalid
            row = {
                **{
                    k: run[k]
                    for k in (
                        "label",
                        "variant",
                        "rate",
                        "rep",
                        "ollama_num_parallel",
                        "sync_workers",
                        "sync_threads",
                        "async_workers",
                        "model",
                    )
                },
                "offered": offered,
                "started": started,
                "dropped": dropped,
                "completed_ok": ok,
                "http_errors": errors,
                "client_timeouts": timeouts,
                "invalid_body": invalid,
                "throughput_rps": ok / dur,
                "fail_pct_of_started": 100 * failed / started if started else float("nan"),
                "dropped_pct_of_offered": 100 * dropped / offered if offered else float("nan"),
                "lat_p50_ms": metric(m, "http_req_duration{scenario:measure}", "med", float("nan")),
                "lat_p95_ms": metric(
                    m, "http_req_duration{scenario:measure}", "p(95)", float("nan")
                ),
                "ok_p50_ms": metric(m, "ok_duration_ms", "med", float("nan")),
                "ok_p95_ms": metric(m, "ok_duration_ms", "p(95)", float("nan")),
                "added_p50_ms": metric(m, "added_latency_ms", "med", float("nan")),
                "added_p95_ms": metric(m, "added_latency_ms", "p(95)", float("nan")),
                "added_ratio_p50": metric(m, "added_ratio", "med", float("nan")),
                "added_ratio_p95": metric(m, "added_ratio", "p(95)", float("nan")),
                "upstream_p50_ms": metric(m, "upstream_ms", "med", float("nan")),
                "upstream_p95_ms": metric(m, "upstream_ms", "p(95)", float("nan")),
            }
            # Critério do nível sustentado (protocolo §7) · sustained-level rule
            row["sustained"] = row["fail_pct_of_started"] < 1 and row["dropped_pct_of_offered"] < 1
            t0, t1 = window(run)
            row.update(docker_stats(results_dir, run["label"], t0, t1))
            row.update(gpu_stats(results_dir, run["label"], t0, t1))
            app_cpu = row.get(f"app-{run['variant']}_cpu_pct_mean")
            row["app_cpu_s_per_req"] = (
                app_cpu / 100 * dur / ok if app_cpu is not None and ok else ""
            )
            rows.append(row)
    if not rows:
        print("nada para juntar")
        return 1
    fields = list(dict.fromkeys(k for r in rows for k in r))
    out = results_dir / "summary.csv"
    with out.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)
    print(f"{len(rows)} execuções -> {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
