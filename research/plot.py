"""Figuras a partir de results/summary.csv · figures from results/summary.csv.

Figura 1: débito (pedidos concluídos/s) contra a taxa oferecida, média ± desvio padrão entre
repetições, uma linha por variante; a diagonal é o débito ideal.
Figura 2: p95 da latência acrescentada (Django) e do tempo do LLM, por taxa e variante.

    uv run --group research python research/plot.py
"""

from __future__ import annotations

import argparse
import csv
import statistics as st
from collections import defaultdict
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

RESULTS = Path(__file__).resolve().parent / "results"
NAMES = {
    "sync": "Síncrona (Gunicorn gthread)",
    "async": "Assíncrona (Uvicorn, CSP síncrono)",
    "async-csp": "Assíncrona (Uvicorn, CSP async)",
}


def load(results_dir: Path) -> dict:
    groups: dict = defaultdict(list)
    with (results_dir / "summary.csv").open(encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            groups[(r["variant"], r["ollama_num_parallel"], int(r["rate"]))].append(r)
    return groups


def mean_sd(rows, key):
    vals = [float(r[key]) for r in rows if r[key] not in ("", "nan")]
    if not vals:
        return float("nan"), 0.0
    return st.mean(vals), (st.stdev(vals) if len(vals) > 1 else 0.0)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--results-dir", default="", help="subpasta dentro de research/results/")
    a = ap.parse_args()
    results_dir = RESULTS / a.results_dir if a.results_dir else RESULTS
    groups = load(results_dir)
    series: dict = defaultdict(list)
    for (variant, par, rate), rows in sorted(groups.items()):
        series[(variant, par)].append((rate, rows))

    plt.rcParams.update({"font.size": 8, "figure.dpi": 300})

    fig, ax = plt.subplots(figsize=(3.5, 2.4))
    top = 0
    for (variant, par), pts in series.items():
        x = [r for r, _ in pts]
        m = [mean_sd(rows, "throughput_rps") for _, rows in pts]
        ax.errorbar(
            x,
            [a for a, _ in m],
            yerr=[b for _, b in m],
            marker="o",
            ms=3,
            capsize=2,
            label=f"{NAMES[variant]}, NUM_PARALLEL={par}",
        )
        top = max(top, *x)
    ax.plot([0, top], [0, top], ls=":", c="grey", lw=0.8, label="débito ideal")
    ax.set_xlabel("Taxa oferecida (pedidos/s)")
    ax.set_ylabel("Débito (pedidos concluídos/s)")
    ax.legend(fontsize=6)
    ax.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(results_dir / "fig-debito.png")
    fig.savefig(results_dir / "fig-debito.pdf")

    fig, ax = plt.subplots(figsize=(3.5, 2.4))
    for (variant, par), pts in series.items():
        x = [r for r, _ in pts]
        for key, ls, what in (("added_p95_ms", "-", "Django"), ("upstream_p95_ms", "--", "LLM")):
            m = [mean_sd(rows, key) for _, rows in pts]
            ax.errorbar(
                x,
                [a / 1000 for a, _ in m],
                yerr=[b / 1000 for _, b in m],
                ls=ls,
                marker="o",
                ms=3,
                capsize=2,
                label=f"{what}, {variant}, P={par}",
            )
    ax.set_xlabel("Taxa oferecida (pedidos/s)")
    ax.set_ylabel("p95 (s)")
    ax.legend(fontsize=6)
    ax.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(results_dir / "fig-p95.png")
    fig.savefig(results_dir / "fig-p95.pdf")
    print("figuras em", results_dir)


if __name__ == "__main__":
    main()
