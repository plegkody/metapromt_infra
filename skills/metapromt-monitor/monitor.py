#!/usr/bin/env python3
"""
metapromt.com server health monitor.
Reads JSON metrics from stdin, renders color-coded bar chart.
"""
import io
import json
import os
import shutil
import sys

# Force UTF-8 output — Windows code page chokes on Unicode otherwise
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

RED = 31
GREEN = 32
YELLOW = 33
CYAN = 36
WHITE = 37

BAR_WIDTH = 40


def _color(val: float, thresholds: list) -> int:
    for lo, hi, code in thresholds:
        if lo <= val < hi:
            return code
    return WHITE


def _bar(label: str, val: float, thresholds: list) -> None:
    code = _color(val, thresholds)
    filled = int(val / 100 * BAR_WIDTH)
    empty = BAR_WIDTH - filled
    bar_str = "█" * filled + "░" * empty
    pct = f"{val:.1f}%".rjust(6)
    print(f"  {label:<10} \033[{code}m{bar_str}\033[0m {pct}")


def _containers_status(status: str) -> int:
    s = status.lower()
    if "healthy" in s or s.startswith("up"):
        return GREEN
    if "unhealthy" in s or s.startswith("exited"):
        return RED
    return YELLOW


def _pct(part: float, total: float) -> float:
    """Percentage of part over total, safe against zero total."""
    return (part / total * 100.0) if total else 0.0


def _human_duration(seconds: int) -> str:
    """Human-readable duration for idle/backend age (35m, 2h, 3d)."""
    try:
        seconds = int(seconds)
    except (TypeError, ValueError):
        return "?"
    if seconds < 60:
        return f"{seconds}s"
    if seconds < 3600:
        return f"{seconds // 60}m"
    if seconds < 86400:
        return f"{seconds // 3600}h"
    return f"{seconds // 86400}d"


def main() -> None:
    data = json.load(sys.stdin)

    uptime: str = data.get("uptime", "?")
    load: list = data.get("load", [0, 0, 0])
    cpu: float = data["cpu"]
    mem: float = data["mem"]
    disk: float = data["disk"]
    swap: float = data.get("swap", 0.0)
    containers: list = data.get("containers", [])
    clickhouse_warning: str | None = data.get("clickhouse_warning")
    postgres: dict | None = data.get("postgres")
    pool: dict | None = data.get("pool")

    CONN_TH = [(0, 60, GREEN), (60, 80, YELLOW), (80, 101, RED)]
    POOL_TH = [(0, 60, GREEN), (60, 80, YELLOW), (80, 101, RED)]

    load_pct = load[0] / os.cpu_count() * 100

    w = shutil.get_terminal_size().columns

    print()
    print("=" * min(w, 72))
    print(f"  metapromt.com  |  Uptime: {uptime}  |  "
          f"Load: {load[0]:.2f} {load[1]:.2f} {load[2]:.2f}")
    print("=" * min(w, 72))
    print()

    print("  Resources")
    print("  " + "─" * 60)

    _bar("CPU used", cpu, [(0, 60, GREEN), (60, 85, YELLOW), (85, 101, RED)])
    _bar("Memory", mem, [(0, 60, GREEN), (60, 85, YELLOW), (85, 101, RED)])
    _bar("Disk /", disk, [(0, 50, GREEN), (50, 80, YELLOW), (80, 101, RED)])
    _bar("Swap", swap, [(0, 10, GREEN), (10, 50, YELLOW), (50, 101, RED)])

    print()
    print(f"  Docker Containers ({len(containers)}/{len(containers)} running)")
    print("  " + "─" * 60)

    for c in containers:
        name = c.get("name", "?")
        status = c.get("status", "?")
        sc = _containers_status(status)
        print(f"  \033[{sc}m\u25cf\033[0m {name:<22} {status}")

    if postgres:
        print()
        print("  Postgres (metapromt)")
        print("  " + "─" * 60)
        total = postgres.get("total", 0)
        max_conn = postgres.get("max_connections", 0)
        active = postgres.get("active", 0)
        idle = postgres.get("idle", 0)
        idle_tx = postgres.get("idle_in_tx", 0)
        long_idle = postgres.get("long_idle", []) or []

        conn_pct = _pct(total, max_conn)
        code = _color(conn_pct, CONN_TH)
        filled = int(min(conn_pct, 100) / 100 * BAR_WIDTH)
        empty = BAR_WIDTH - filled
        bar_str = "█" * filled + "░" * empty
        print(f"  {'Connections':<10} \033[{code}m{bar_str}\033[0m "
              f"{conn_pct:>5.1f}%  ({total}/{max_conn})")
        print(f"  {'':10} Active: {active}   Idle: {idle}   Idle in tx: {idle_tx}")

        n_long = len(long_idle)
        if n_long:
            lcode = GREEN if n_long == 0 else (YELLOW if n_long <= 3 else RED)
            print(f"  \033[{lcode}mLong-idle backends (leak candidates): {n_long}\033[0m")
            for b in long_idle[:8]:
                pid = b.get("pid", "?")
                usename = b.get("usename", "?")
                client = b.get("client_addr", "?")
                idle_sec = b.get("idle_seconds", 0)
                backend_sec = b.get("backend_seconds", 0)
                print(f"    pid={pid} {usename} {client} "
                      f"idle {_human_duration(idle_sec)} "
                      f"(backend {_human_duration(backend_sec)})")
        else:
            print("  Long-idle backends (leak candidates): 0 \u2713")

    if pool:
        print()
        print("  Connection Pool (single-worker snapshot)")
        print("  " + "─" * 60)
        if not pool.get("enabled"):
            print("  Pooling disabled (POSTGRES_USE_CONNECTION_POOL=false)")
        else:
            pools = pool.get("pools", []) or []
            if not pools:
                print("  No pools initialized yet")
            for p in pools:
                dbname = p.get("database", "?")
                busy = p.get("busy", 0)
                p_max = p.get("max", 0)
                pct = _pct(busy, p_max)
                code = _color(pct, POOL_TH)
                filled = int(min(pct, 100) / 100 * BAR_WIDTH)
                empty = BAR_WIDTH - filled
                bar_str = "█" * filled + "░" * empty
                print(f"  {dbname:<10} \033[{code}m{bar_str}\033[0m "
                      f"{pct:>5.1f}%  (busy {busy}/{p_max})")

    print()
    print("  Legend:  \033[32m\u2588 green (OK)\033[0m  "
          "\033[33m\u2588 yellow (warn)\033[0m  "
          "\033[31m\u2588 red (critical)\033[0m")
    print()

    if clickhouse_warning:
        print(f"  ClickHouse: {clickhouse_warning}")
        print("  " + "─" * 60)
        print()

    healthy = all(_color(val, thresh) == GREEN
                  for val, thresh in [
                      (cpu, [(0, 60, GREEN), (60, 85, YELLOW), (85, 101, RED)]),
                      (mem, [(0, 60, GREEN), (60, 85, YELLOW), (85, 101, RED)]),
                      (disk, [(0, 50, GREEN), (50, 80, YELLOW), (80, 101, RED)]),
                      (swap, [(0, 10, GREEN), (10, 50, YELLOW), (50, 101, RED)]),
                  ])

    if postgres:
        conn_pct = _pct(postgres.get("total", 0), postgres.get("max_connections", 0))
        healthy = healthy and _color(conn_pct, CONN_TH) == GREEN
        healthy = healthy and not (postgres.get("long_idle") or [])

    if pool and pool.get("enabled"):
        for p in pool.get("pools", []) or []:
            busy_pct = _pct(p.get("busy", 0), p.get("max", 0))
            healthy = healthy and _color(busy_pct, POOL_TH) == GREEN

    if healthy:
        print("  All systems nominal \u2713")
    else:
        print("  \033[33mSome metrics require attention\033[0m")
    print()

    sys.stdout.flush()


if __name__ == "__main__":
    main()
