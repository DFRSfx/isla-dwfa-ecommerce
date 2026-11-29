#!/usr/bin/env python3
"""Mede latência (mediana, p95) e métricas Server-Timing de um endpoint da API (Ficha 06).

Uso:
    python scripts/measure.py orders/ -u gestor -p pass1234
    python scripts/measure.py http://localhost:8000/api/v1/orders/ -u gestor -p pass1234 -n 30
"""

from __future__ import annotations

import argparse
import json
import re
import statistics
import sys
import time
import urllib.error
import urllib.request

SERVER_TIMING_APP_RE = re.compile(r"app;dur=([\d.]+)")
SERVER_TIMING_DB_RE = re.compile(r'db;dur=([\d.]+)(?:;desc="(\d+) queries")?')


def login(base_url: str, username: str, password: str) -> str:
    url = f"{base_url.rstrip('/')}/auth/token/"
    body = json.dumps({"username": username, "password": password}).encode()
    req = urllib.request.Request(
        url,
        data=body,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            return json.loads(resp.read().decode())["access"]
    except urllib.error.HTTPError as exc:
        sys.exit(f"login falhou: HTTP {exc.code} ({exc.read().decode(errors='ignore')[:200]})")


def fetch_once(
    url: str, token: str | None
) -> tuple[int, float, float | None, float | None, int | None]:
    headers = {"Accept": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(url, headers=headers)
    t0 = time.perf_counter()
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            resp.read()
            elapsed_ms = (time.perf_counter() - t0) * 1000
            st = resp.headers.get("Server-Timing", "")
            status = resp.status
    except urllib.error.HTTPError as exc:
        exc.read()
        elapsed_ms = (time.perf_counter() - t0) * 1000
        st = exc.headers.get("Server-Timing", "")
        status = exc.code

    app_match = SERVER_TIMING_APP_RE.search(st)
    db_match = SERVER_TIMING_DB_RE.search(st)
    app_ms = float(app_match.group(1)) if app_match else None
    db_ms = float(db_match.group(1)) if db_match else None
    db_queries = int(db_match.group(2)) if db_match and db_match.group(2) else None
    return status, elapsed_ms, app_ms, db_ms, db_queries


def percentile(values: list[float], p: float) -> float:
    ordered = sorted(values)
    idx = min(len(ordered) - 1, max(0, int(round((p / 100) * len(ordered) + 0.5)) - 1))
    return ordered[idx]


def main() -> None:
    parser = argparse.ArgumentParser(description="Mede um endpoint da API (Ficha 06).")
    parser.add_argument("endpoint", help="Caminho relativo (ex.: orders/) ou URL completo")
    parser.add_argument("--base", default="http://localhost:8000/api/v1", help="URL base da API")
    parser.add_argument("-u", "--username", help="Utilizador para login JWT")
    parser.add_argument("-p", "--password", help="Password para login JWT")
    parser.add_argument("--token", help="Access token JWT (evita login repetido)")
    parser.add_argument("-n", "--runs", type=int, default=30, help="Número de pedidos medidos")
    parser.add_argument("--warmup", type=int, default=3, help="Pedidos de aquecimento")
    args = parser.parse_args()

    if args.endpoint.startswith(("http://", "https://")):
        url = args.endpoint
        base_url = url.split("/api/v1")[0] + "/api/v1"
    else:
        base_url = args.base.rstrip("/")
        url = f"{base_url}/{args.endpoint.lstrip('/')}"

    token = args.token
    if not token and args.username and args.password:
        token = login(base_url, args.username, args.password)

    for _ in range(args.warmup):
        fetch_once(url, token)

    client_ms: list[float] = []
    app_ms_list: list[float] = []
    db_ms_list: list[float] = []
    queries_list: list[int] = []
    statuses: set[int] = set()

    for _ in range(args.runs):
        st, c_ms, a_ms, d_ms, q = fetch_once(url, token)
        statuses.add(st)
        client_ms.append(c_ms)
        if a_ms is not None:
            app_ms_list.append(a_ms)
        if d_ms is not None:
            db_ms_list.append(d_ms)
        if q is not None:
            queries_list.append(q)

    print(f"endpoint: {url}")
    print(f"status:   {sorted(statuses)} ({args.runs} runs, {args.warmup} warmup)")
    print(
        f"cliente:  mediana={statistics.median(client_ms):.1f} ms  "
        f"p95={percentile(client_ms, 95):.1f} ms"
    )
    if queries_list and db_ms_list and app_ms_list:
        print(
            f"servidor: queries={int(statistics.median(queries_list))}  "
            f"db_mediana={statistics.median(db_ms_list):.1f} ms  "
            f"db_p95={percentile(db_ms_list, 95):.1f} ms  "
            f"app_mediana={statistics.median(app_ms_list):.1f} ms"
        )


if __name__ == "__main__":
    main()
