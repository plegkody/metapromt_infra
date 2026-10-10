---
name: metapromt-litellm-spend
description: Query MetaPromt LiteLLM spend/token costs from PostgreSQL on ruvds-de via SSH, output formatted Excel report. Authoritative content lives in the metapromt_infra repo (D:\DEV\metapromt_infra\servers\metapromt-ruvds-de\skills\metapromt-litellm-spend\).
compatibility: opencode
---

# Skill: metapromt-litellm-spend

> **Canonical location:** `D:\DEV\metapromt_infra\servers\metapromt-ruvds-de\skills\metapromt-litellm-spend\`.
> Moved here from the global skill root `~/.config/opencode/skill/litellm-spend` (global tree
> keeps only a redirect stub). Connection parameters (master key, DB) live in the git-ignored
> `D:\DEV\metapromt_infra\secrets\metapromt-ruvds-de.env`.

Query LiteLLM spend/token costs from PostgreSQL via SSH, output formatted Excel
report with auto-open.

## Trigger phrases

Use this skill when user asks about:
- "посчитай затраты по токенам" / "token costs" / "spend report"
- "затраты по клиенту/команде <name>"
- "сколько потратил <client>" / "spend breakdown"
- "отчёт по расходам LiteLLM"

## First-time setup (for new team members)

### 1. Prerequisites

- **Python 3.10+** with `openpyxl` installed:
  ```
  pip install openpyxl
  ```
- **SSH access** to the server that hosts LiteLLM (SSH key configured)

### 2. Configure SSH access

The script uses SSH to reach the LiteLLM server. You need a working SSH config
entry. Example `~/.ssh/config`:

```
Host ruvds-de
    HostName <SERVER_IP>
    User root
    Port 22
    IdentityFile ~/.ssh/your_private_key
    IdentitiesOnly yes
```

Verify SSH works:
```
ssh ruvds-de "hostname"
```

### 3. Set up PostgreSQL password on the server

The script connects to PostgreSQL **on the server** via `psql`. You need a
`.pgpass` file on the server for passwordless access. Example command:

```bash
ssh ruvds-de 'echo "127.0.0.1:5432:litellm_db:<pg_user>:<pg_password>" > ~/.pgpass; chmod 600 ~/.pgpass'
```

Replace `<pg_user>` and `<pg_password>` with actual values (find them in
`/srv/litellm/.env` on the server — look for `DATABASE_URL`).

### 4. Create your .env file

Copy the template and fill in your credentials:

```
cd C:\path\to\litellm-spend
copy .env.example .env
notepad .env
```

Required variables:

| Variable | Description | Where to find it |
|---|---|---|
| `LITELLM_SSH_HOST` | SSH host alias (e.g. `ruvds-de`) | Your `~/.ssh/config` |
| `LITELLM_SSH_USER` | SSH user (e.g. `root`) | Your SSH config |
| `LITELLM_MASTER_KEY` | LiteLLM admin API key (starts with `sk-`) | Server: `/srv/litellm/.env` → `LITELLM_MASTER_KEY` |

Optional (defaults are standard LiteLLM Docker setup):

| Variable | Default | Description |
|---|---|---|
| `LITELLM_PG_HOST` | `127.0.0.1` | PostgreSQL host (on server) |
| `LITELLM_PG_PORT` | `5432` | PostgreSQL port |
| `LITELLM_PG_USER` | `plegkody` | PostgreSQL user |
| `LITELLM_PG_DB` | `litellm_db` | Database name |

### 5. Verify setup

```powershell
python query_spend.py --list-teams
```

Should print a table of all teams with their total spend.

## Usage (daily workflow)

### List all teams (overview):
```powershell
python query_spend.py --list-teams
```

### Auto-discovery mode (recommended — finds all months with activity):
```powershell
python query_spend.py --team-alias "bullead"
```
Automatically discovers every month where the team had spend > 0.

### Specific date periods (via JSON file):
```powershell
# Create periods file
echo '[["2026-02-06","2026-03-10"],["2026-04-13","2026-04-20"]]' > %TEMP%\opencode\periods.json

# Query with periods
python query_spend.py --team-alias "bullead" --periods-file %TEMP%\opencode\periods.json
```

### Query by team UUID (exact match):
```powershell
python query_spend.py --team-id "8cf6ace8-bf8b-4d7b-8f8e-1749006ea92c"
```

### Query by API key alias:
```powershell
python query_spend.py --key-alias "metapromt_bullead"
```

### Custom output path:
```powershell
python query_spend.py --team-alias "bullead" --output "C:\Reports\bullead_spend.xlsx"
```

## Output

Two-sheet Excel workbook:
- **Summary**: period totals (spend, requests, token breakdown)
- **By Model**: model-level spend per period
- Auto-opens in Excel after generation
- Default path: `%TEMP%\opencode\litellm_spend_<team>_<timestamp>.xlsx`

## Troubleshooting

| Problem | Solution |
|---|---|
| `Missing required environment variables` | Copy `.env.example` → `.env`, fill in values |
| `SSH: Connection refused` | Check SSH config, server reachable |
| `No teams found or API unreachable` | Check `LITELLM_MASTER_KEY` is correct and server is running |
| `No data returned from query` | Team may have no spend in the queried periods |
| `base64: command not found` | (On server) install coreutils or use `base64` from git |

## Architecture

```
litellm-spend/
├── SKILL.md           # This file (agent instructions)
├── query_spend.py     # Main script
├── .env.example       # Template for credentials (safe to share)
├── .env               # Your actual credentials (DO NOT SHARE — gitignored)
└── .gitignore         # Prevents committing .env
```

The script:
1. Reads credentials from `.env` (no hardcoded secrets)
2. SSHes into the server (`LITELLM_SSH_HOST`)
3. Uses `curl` on the server to call LiteLLM Admin API (localhost:4000)
   — discovers teams and keys
4. Uses `psql` on the server to query `LiteLLM_SpendLogs` table
   — full historical data (API only returns ~30 days)
5. Parses results, creates formatted `.xlsx` with openpyxl
6. Opens Excel automatically

**Source of truth**: `LiteLLM_SpendLogs` table in `litellm_db` PostgreSQL database.
Do NOT use LiteLLM REST API for spend data — it truncates to ~30 days.

Base directory for this skill: D:\DEV\metapromt_infra\servers\metapromt-ruvds-de\skills\metapromt-litellm-spend
