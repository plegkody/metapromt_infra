---
name: metapromt-litellm-restart
description: Check MetaPromt LiteLLM embedding health and error-log stats, restart the LiteLLM container on ruvds-de if embeddings are broken. Authoritative content lives in the metapromt_infra repo (D:\DEV\metapromt_infra\servers\metapromt-ruvds-de\skills\metapromt-litellm-restart\).
compatibility: opencode
---

# Skill: metapromt-litellm-restart

> **Canonical location:** `D:\DEV\metapromt_infra\servers\metapromt-ruvds-de\skills\metapromt-litellm-restart\`.
> Moved here from the global skill root `~/.config/opencode/skill/litellm-restart` (loaded directly via `skills.paths`). Connection parameters live in the git-ignored
> `D:\DEV\metapromt_infra\secrets\metapromt-ruvds-de.env`.

Check LiteLLM embedding health and error-log stats, and restart the LiteLLM
container automatically if embeddings are broken. Fixes the recurring
`litellm.InternalServerError: OpenAIException - Connection error (Model
Group=text-embedding-3-large)` caused by httpx connection-pool degradation in the
old `rollback-local` image (litellm 1.81.1).

## Trigger phrases

Use this skill when the user asks to:
- "перезагрузи LiteLLM" / "restart LiteLLM"
- "проверь статус эмбеддингов" / "check embeddings" / "embedding упали"
- "сколько ошибок по text-embedding за последний час"

## What it does (single command)

The script `check_restart.py` runs a self-contained collector on the server that:

1. **Snapshot** — litellm version + container uptime/status.
2. **Log stats** — counts embedding requests (success / failure) over the last
   `ERROR_WINDOW_MINUTES` from `LiteLLM_SpendLogs` in PostgreSQL (source of truth;
   `LiteLLM_ErrorLogs` is not populated for these failures).
3. **Probe** — sends a real `POST /v1/embeddings` (model from `.env`), retries up to
   `MAX_ATTEMPTS` times.
4. **Restart** — if every probe failed, restarts the container **immediately
   (default, no confirmation)** and polls until recovery. `--no-restart` disables
   this and waits for confirmation instead.

The master key is read from `/srv/litellm/.env` **on the server** and passed via
Python `urllib` — never through a shell command line. SQL runs via `psql -w`
(reads `~/.pgpass`, never prompts) using list-arg subprocess.

## Usage

```powershell
cd D:\DEV\metapromt_infra\servers\metapromt-ruvds-de\skills\metapromt-litellm-restart
python check_restart.py                  # full check, AUTO-restart if broken (default)
python check_restart.py --no-restart     # check only, do NOT restart — wait for confirmation
python check_restart.py --force-restart  # restart unconditionally
python check_restart.py --window 30      # count errors over the last 30 min instead of 60
```

## Config (.env)

| Variable | Default | Description |
|---|---|---|
| `LITELLM_SSH_HOST` | `ruvds-de` | SSH host alias (from `~/.ssh/config`) |
| `EMBEDDING_MODEL` | `text-embedding-3-large` | Model to probe + count in logs |
| `MAX_ATTEMPTS` | `3` | Probe attempts before declaring failure |
| `ATTEMPT_DELAY` | `5` | Seconds between failed probes |
| `RESTART_READY_TIMEOUT` | `120` | Max seconds to wait for recovery after restart |
| `READY_POLL_INTERVAL` | `3` | Poll interval during recovery wait |
| `ERROR_WINDOW_MINUTES` | `60` | Look-back window for error counting |

No secrets are stored locally — the master key and DB credentials live on the server.

## Output

Color-coded report:
- **Error log stats** — total / success / failure count over the window + last failure time.
- **Health probe** — per-attempt HTTP code and latency.
- **Green** — embeddings healthy, no restart.
- **Yellow** — restart performed (shows `docker compose restart` duration + ready time),
  or `--no-restart` with "waiting for confirmation".
- **Red** — still failing after restart (check the printed error detail).

## Notes / pitfalls

- **Restart time**: `docker compose restart litellm` returns in ~2–3 s, but the service
  takes **~30–35 s** to be fully ready to serve embeddings. The script polls and reports
  the real ready time.
- **JWT secret**: `LITELLM_JWT_SECRET` is set in `/srv/litellm/.env`, so restarting does
  **not** invalidate Admin UI sessions.
- **`unhealthy` status is a false positive** for `rollback-local` (no `curl` inside) —
  ignore it; the embedding probe is the real signal.
- **Log source**: `LiteLLM_SpendLogs.status` (`success`/`failure`), filtered by
  `model ILIKE '%<EMBEDDING_MODEL>%'`. `LiteLLM_ErrorLogs` stays empty for these
  connection failures — do not rely on it.
- **SSH one-liner**: the collector is base64-encoded and piped to `python3` — never use
  heredocs or nested quotes through PowerShell SSH (they get mangled).
- This is the **operational workaround**. The permanent fix is upgrading the image
  `rollback-local` → `main-stable` (newer httpx cleans up stale pools).

## Lessons learned

- **Latency is a leading indicator.** Even when the probe returns HTTP 200, a slow answer
  (observed: **11.7 s** before restart vs **0.3 s** after, on a container up 9 days) means the
  httpx pool is already degraded — a failure burst is likely within hours. Treat a multi-second
  probe on an old container as a reason to restart even before the 500s start.
- **A single `--no-restart` probe does not prove health.** The failure mode is intermittent
  (bursts, typically in the 05:00–09:00 morning window when bulk generation runs). When the
  incident report says "it fails", also look at the daily history (see next bullet) instead of
  concluding "no problem" from one green probe.
- **Per-day failure history** (to prove recurrence / date the onset) — one SSH call, SQL passed
  as base64 to a temp file to avoid PowerShell quoting issues:

  ```sql
  SELECT to_char("startTime",'DD.MM HH24:00') AS bucket,
         count(*) AS total,
         count(*) FILTER (WHERE status='failure') AS fails
  FROM "LiteLLM_SpendLogs"
  WHERE model ILIKE '%text-embedding-3-large%'
    AND "startTime" > now() - interval '12 days'
  GROUP BY 1 ORDER BY min("startTime");
  ```

  `psql -w -h 127.0.0.1 -U plegkody -d litellm_db` reads `~/.pgpass`, so no password is needed.
  Do **not** build this query with nested quotes inside a PowerShell `ssh "..."` argument — the
  shell strips them and psql fails with a syntax error.
- **The failures are not persisted on the platform side.** `workflow_step_runs.error_data` and
  `logs` on prod contain no `OpenAIException` rows for these incidents; the error only reaches
  the calling code and the API response. So `LiteLLM_SpendLogs` is the authoritative history.
- **Report the real ready time, not the compose command time.** `docker compose restart` returns
  in ~3 s, but the first successful embedding can take ~39 s (38.9 s observed).


Base directory for this skill: D:\DEV\metapromt_infra\servers\metapromt-ruvds-de\skills\metapromt-litellm-restart
