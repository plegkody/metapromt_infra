---
name: metapromt-monitor
description: Collect and display MetaPromt production-server health metrics (CPU, memory, disk, swap, Docker containers, ClickHouse warnings, and Postgres connection-pool occupancy / leaked idle-backend detection) as a color-coded bar chart with automatic threshold warnings. The production server address is the `metapromt-prod` entry in the global `servers.yaml`. Authoritative content lives in the metapromt_infra repo (D:\DEV\metapromt_infra\skills\metapromt-monitor\).
compatibility: opencode
---

# Metapromt Server Resources Monitor

> **Canonical location:** `D:\DEV\metapromt_infra\skills\metapromt-monitor\` (company-wide skill).
> The global skill root keeps only a redirect stub. The server address is the registry key
> `metapromt-prod` in `~/.config/opencode/servers.yaml`.

Collect server health metrics from the production server (`ssh {{metapromt-prod.ssh_alias}}`) and render them as a color-coded bar chart.

**Triggers**: user asks about server health, resources, load, disk space, or "how is the server doing" (including Russian: "как сервер", "показатели сервера", etc.).

---

## Workflow

### Phase 1 — Collect raw data via SSH

Use `desktop-commander_start_process` to run this command:

```powershell
ssh smartape-1 "echo '=== CPU ==='; top -bn1 | head -5; echo '=== MEMORY ==='; free -h; echo '=== DISK ==='; df -h /; echo '=== SWAP ==='; swapon --show; echo '=== DOCKER ==='; docker ps --format 'table {{.Names}}\t{{.Status}}\t{{.Image}}'; echo '=== UPTIME ==='; uptime"
```

Parameters: `timeout_ms=30000`, `shell=powershell.exe`

Wait for the process to complete, then read the full output.

### Phase 1b — Collect Postgres connection-pool data (leak detection)

Run a second command to query `pg_stat_activity` in the `metapromt-age-prod` container. Use the
PowerShell **stdin-pipe** pattern (NOT `-c "…"`, which breaks on the shell quoting chain):

```powershell
$sql = @"
SELECT 'AGG|' || count(*) || '|' || count(*) FILTER (WHERE state='active') || '|' || count(*) FILTER (WHERE state='idle') || '|' || count(*) FILTER (WHERE state='idle in transaction') || '|' || (SELECT setting FROM pg_settings WHERE name='max_connections') FROM pg_stat_activity WHERE datname='metapromt';
SELECT 'IDLE|' || pid || '|' || coalesce(usename,'') || '|' || coalesce(client_addr::text,'') || '|' || round(extract(epoch from now()-state_change))::int || '|' || round(extract(epoch from now()-backend_start))::int FROM pg_stat_activity WHERE datname='metapromt' AND state='idle' AND state_change < now() - interval '30 minutes' ORDER BY state_change;
"@
$sql | ssh -o BatchMode=yes smartape-1 docker exec -i metapromt-age-prod psql -U metapromt -d metapromt -t -A
```

Output lines:
- `AGG|total|active|idle|idle_in_tx|max_connections` (one row).
- `IDLE|pid|usename|client_addr|idle_seconds|backend_seconds` (one row per leak candidate; empty = none).

The `IDLE` rows are **leak candidates**: connections `idle` for more than 30 minutes. A healthy
pool keeps only `minconn` idle spares (reused constantly); many long-idle backends mean threads
died without returning their connection to the pool — the "connection pool exhausted" precursor.

Optionally also fetch the per-process pool occupancy from the backend (hits **one** of the
`--workers 3` processes, so it is a single-worker snapshot, not an aggregate):

```powershell
ssh -o BatchMode=yes smartape-1 "curl -fsS http://127.0.0.1:8000/health/pool"
```

### Phase 2 — Parse and create metrics JSON

Use `desktop-commander_write_file` to create a JSON file at `C:\Users\plegk\AppData\Local\Temp\opencode\server_metrics.json`.

**Parsing rules** (apply to the SSH output from Phase 1):

| Field | Source | Extraction |
|-------|--------|------------|
| `uptime` | `=== UPTIME ===` line | Format: `<days>d <hours>h` (e.g., `up 49 days, 8:39` → `49d 8h`) |
| `load` | Same uptime line | Three float values from `load average: x, y, z` → `[x, y, z]` |
| `cpu` | `%Cpu(s):` line | Sum of `us` + `sy` values (first two comma-separated fields after the colon). This is the total % CPU used. |
| `mem` | `=== MEMORY ===` section, `Mem:` line | `used / total * 100` rounded to 1 decimal. Values are in Gi or Mi — parse numbers accordingly. |
| `disk` | `=== DISK ===` section, `/dev/vda1` line | `Use%` column — strip `%`, parse as float |
| `swap` | `=== SWAP ===` section | If `swapon --show` has no output → `0.0`. If it has a line, parse `used / total * 100`. |
| `containers` | `=== DOCKER ===` section | Each row after the header `NAMES STATUS IMAGE` — extract `name` (1st column) and `status` (2nd column). Format as array of `{"name": "...", "status": "..."}`. |
| `clickhouse_warning` | Any line mentioning `ClickHouse` | If non-critical (compatibility issue), extract a short summary. Omit the field if no ClickHouse errors found. |
| `postgres` | Phase 1b output | Parse the `AGG` line into `{"total", "active", "idle", "idle_in_tx", "max_connections"}` (ints). Parse each `IDLE` line into an entry of `long_idle`: `{"pid", "usename", "client_addr", "idle_seconds", "backend_seconds"}`. Omit `long_idle` (or set `[]`) when there are no `IDLE` rows. |
| `pool` | `/health/pool` output (optional) | Pass through the `pool` object verbatim (`{"enabled": bool, "pools": [{"database","busy","idle","max","min"}]}`). Omit the field if the endpoint was not queried or unreachable. |

**JSON schema:**

```json
{
  "uptime": "49d 8h",
  "load": [0.43, 0.47, 0.45],
  "cpu": 24.3,
  "mem": 33.3,
  "disk": 49.0,
  "swap": 0.0,
  "containers": [
    {"name": "langfuse-web", "status": "Up 7 days"},
    {"name": "langfuse-postgres", "status": "Up 7 weeks (healthy)"}
  ],
  "clickhouse_warning": "1 non-critical error (Langfuse compat, May 30)",
  "postgres": {
    "total": 15,
    "active": 1,
    "idle": 14,
    "idle_in_tx": 0,
    "max_connections": 300,
    "long_idle": [
      {"pid": 92, "usename": "metapromt", "client_addr": "172.18.0.1/32", "idle_seconds": 2127, "backend_seconds": 2127}
    ]
  },
  "pool": {
    "enabled": true,
    "pools": [
      {"database": "metapromt", "busy": 3, "idle": 1, "max": 60, "min": 1}
    ]
  }
}
```

### Phase 3 — Render the chart

Run monitor.py with the JSON data:

```powershell
python C:\Users\plegk\.agents\skills\metapromt-monitor\monitor.py < C:\Users\plegk\AppData\Local\Temp\opencode\server_metrics.json
```

If the current console encoding doesn't support Unicode, prepend `$env:PYTHONIOENCODING='utf-8';` to the command.

### Phase 4 — Cleanup (optional)

Remove the temp JSON file:

```powershell
Remove-Item -LiteralPath C:\Users\plegk\AppData\Local\Temp\opencode\server_metrics.json
```

---

## Thresholds (built into monitor.py)

| Metric | Green | Yellow | Red |
|--------|-------|--------|-----|
| CPU used | 0–60% | 60–85% | 85%+ |
| Memory | 0–60% | 60–85% | 85%+ |
| Disk / | 0–50% | 50–80% | 80%+ |
| Swap | 0–10% | 10–50% | 50%+ |
| Postgres connections (of `max_connections`) | 0–60% | 60–80% | 80%+ |
| Pool busy (of `max`, per process) | 0–60% | 60–80% | 80%+ |
| Long-idle backends | 0 | 1–3 | 4+ |

---

## Reset Stuck Backends (explicit action ONLY)

Monitoring is **read-only by default**. Terminating backends or restarting services is a
**disruptive action** — perform it **only when the operator explicitly asks** ("сбрось зависшие
соединения", "terminate", "перезапусти api"), never automatically from a health report.

Two options, in increasing blast radius:

**A — Terminate specific orphaned backends (surgical).** From the `IDLE` leak-candidate list,
terminate only the pids the operator selected:

```powershell
$pids = "92,179,260"   # operator-approved pids only
$sql = "SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE pid IN ($pids);"
$sql | ssh -o BatchMode=yes smartape-1 docker exec -i metapromt-age-prod psql -U metapromt -d metapromt -t -A
```

Note: terminating a pooled idle backend leaves a dead slot in that process's pool; psycopg2
detects the dead connection on next borrow and replaces it automatically. For a hard reset of
leaked **in-process** slots (`busy` stuck at `max`), use option B.

**B — Restart the API service (reclaims leaked in-process connections).** This is a production
restart — require explicit permission (see the production-infra rule):

```powershell
ssh -o BatchMode=yes smartape-1 "sudo systemctl restart metapromt-api"
```

The worker tier (`metapromt-worker`) is separate and only restarted if its own pool is the problem.

---

## Known Issues

- **Desktop-commander `start_process`** on Windows: SSH may show `Pseudo-terminal will not be allocated because stdin is not a terminal.` — this is harmless, ignore it.
- **ClickHouse v26** with Langfuse: may log non-critical `UNKNOWN_IDENTIFIER` errors for `ttl` column — not a real problem.
- If SSH fails with key auth issues, verify that `ssh plegkody@192.168.1.51` works in a regular terminal first — the server key (SHA256:WFI6vtCggh0dBmfsYP9N4mCwy+/VNYaH9YU85szYU6U) should be in `known_hosts`.
