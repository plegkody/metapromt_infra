#!/usr/bin/env python3
"""
LiteLLM Spend Query — query LiteLLM PostgreSQL server via SSH and output Excel report.

Configuration: copy .env.example to .env, fill in your server details.
All secrets (passwords, API keys) go in .env — never commit that file.

Usage:
    python query_spend.py --list-teams
    python query_spend.py --team-alias "bullead"
    python query_spend.py --team-id "UUID" --periods-file periods.json
    python query_spend.py --key-alias "my_key"
"""

import argparse
import base64 as b64
import json
import os
import subprocess
import sys
from datetime import datetime
from pathlib import Path

import openpyxl
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

# ---------------------------------------------------------------------------
# Configuration — loaded from environment (set in .env file or system env)
# ---------------------------------------------------------------------------

SKILL_DIR = Path(__file__).resolve().parent
OUTPUT_DIR = Path(os.environ.get("TEMP", "/tmp")) / "opencode"


def _env(key: str, default: str = "") -> str:
    """Get required or optional env var, with validation."""
    val = os.environ.get(key, default)
    return val


def load_env() -> dict:
    """Load .env file from skill directory if present. Returns dict of missing required vars."""
    env_file = SKILL_DIR / ".env"
    if env_file.is_file():
        with open(env_file, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                key, _, val = line.partition("=")
                key = key.strip()
                val = val.strip().strip('"').strip("'")
                if key not in os.environ:
                    os.environ[key] = val

    missing = []
    for required_var in REQUIRED_VARS:
        if not _env(required_var):
            missing.append(required_var)
    return missing


REQUIRED_VARS = [
    "LITELLM_SSH_HOST",
    "LITELLM_SSH_USER",
    "LITELLM_MASTER_KEY",
]

# SSH connection to the server hosting LiteLLM
SSH_HOST = ""       # set from env after load_env()
SSH_USER = ""       # set from env after load_env()
SSH_OPTS: list[str] = []

# LiteLLM PostgreSQL connection (on the server, via SSH)
PG_HOST = ""
PG_PORT = ""
PG_USER = ""
PG_DB = ""

# LiteLLM API master key
MASTER_KEY = ""

# ---------------------------------------------------------------------------
# Excel styles
# ---------------------------------------------------------------------------

HEADER_FONT = Font(name="Calibri", bold=True, color="FFFFFF", size=11)
HEADER_FILL = PatternFill(start_color="2F5496", end_color="2F5496", fill_type="solid")
THIN_BORDER = Border(
    left=Side(style="thin"),
    right=Side(style="thin"),
    top=Side(style="thin"),
    bottom=Side(style="thin"),
)
TOTAL_FONT = Font(name="Calibri", bold=True, size=11)
DOLLAR_FORMAT = "#,##0.0000"
INT_FORMAT = "#,##0"


# ---------------------------------------------------------------------------
# SSH / PostgreSQL helpers
# ---------------------------------------------------------------------------

def _init_config():
    """Called once at startup — reads env and sets globals."""
    global SSH_HOST, SSH_USER, SSH_OPTS, PG_HOST, PG_PORT, PG_USER, PG_DB, MASTER_KEY

    missing = load_env()
    if missing:
        print(
            "ERROR: Missing required environment variables.\n"
            "Copy .env.example to .env and fill in your credentials:\n"
            f"  {SKILL_DIR / '.env.example'}\n\n"
            f"Missing: {', '.join(missing)}\n"
            "Or set them directly in your shell:\n"
            "  set LITELLM_SSH_HOST=ruvds-de\n"
            "  set LITELLM_SSH_USER=root\n"
            "  set LITELLM_MASTER_KEY=sk-...",
            file=sys.stderr,
        )
        sys.exit(1)

    SSH_HOST = _env("LITELLM_SSH_HOST")
    SSH_USER = _env("LITELLM_SSH_USER", "root")
    SSH_OPTS = [
        "ssh", "-o", "RequestTTY=no", "-o", "RemoteCommand=none",
        "-o", "ConnectTimeout=10",
        f"{SSH_USER}@{SSH_HOST}",
    ]
    PG_HOST = _env("LITELLM_PG_HOST", "127.0.0.1")
    PG_PORT = _env("LITELLM_PG_PORT", "5432")
    PG_USER = _env("LITELLM_PG_USER", "plegkody")
    PG_DB = _env("LITELLM_PG_DB", "litellm_db")
    MASTER_KEY = _env("LITELLM_MASTER_KEY")


def run_ssh(command: str, timeout: int = 30) -> str:
    """Run command on the target server via SSH, return stdout."""
    full_cmd = SSH_OPTS + [command]
    result = subprocess.run(
        full_cmd, capture_output=True, text=True, timeout=timeout
    )
    if result.returncode != 0 and result.stderr:
        stderr_clean = result.stderr.strip()
        if "Connection to" not in stderr_clean:
            print(f"SSH warning: {stderr_clean}", file=sys.stderr)
    return result.stdout


def run_psql(sql: str, timeout: int = 60) -> str:
    """Run SQL on remote PostgreSQL via SSH+psql, return stdout."""
    b64_sql = b64.b64encode(sql.encode("utf-8")).decode("ascii")
    return run_ssh(
        f"echo '{b64_sql}' | base64 -d > /tmp/litellm_spend_query.sql; "
        f"PGPASSFILE=~/.pgpass psql -h {PG_HOST} -p {PG_PORT} "
        f"-U {PG_USER} -d {PG_DB} -f /tmp/litellm_spend_query.sql -t -A -F '|'",
        timeout=timeout,
    )


# ---------------------------------------------------------------------------
# LiteLLM API helpers (run via SSH to hit localhost on the server)
# ---------------------------------------------------------------------------

def _api_get(path: str, timeout: int = 20) -> dict | list | None:
    """GET request to LiteLLM API running on the server's localhost:4000."""
    cmd = (
        f"curl -sf http://127.0.0.1:4000{path} "
        f"-H 'Authorization: Bearer {MASTER_KEY}' "
        f"--connect-timeout 10"
    )
    output = run_ssh(cmd, timeout=timeout)
    try:
        return json.loads(output)
    except (json.JSONDecodeError, TypeError):
        print(f"API error for {path}: {output[:200]}", file=sys.stderr)
        return None


# ---------------------------------------------------------------------------
# Team / key discovery
# ---------------------------------------------------------------------------

def list_teams() -> list[dict]:
    """Return all teams from LiteLLM API."""
    data = _api_get("/team/list")
    if isinstance(data, list):
        return data
    return []


def find_team(alias: str) -> dict | None:
    """Fuzzy-match team by alias (case-insensitive substring)."""
    alias_lower = alias.lower()
    for t in list_teams():
        if alias_lower in t.get("team_alias", "").lower():
            return t
    return None


def find_key_info(alias: str) -> dict | None:
    """Fuzzy-match API key by alias."""
    data = _api_get("/key/list")
    if not data:
        return None
    hashes = data.get("keys", [])
    alias_lower = alias.lower()
    for h in hashes:
        info_data = _api_get(f"/key/info?key={h}")
        if not info_data:
            continue
        info = info_data.get("info", {})
        if alias_lower in info.get("key_alias", "").lower():
            return info
    return None


# ---------------------------------------------------------------------------
# PostgreSQL spend queries
# ---------------------------------------------------------------------------

def _build_periods_cte(periods: list[tuple[str, str]]) -> str:
    """Build a SQL CTE for named date periods."""
    parts = []
    for i, (start, end) in enumerate(periods, 1):
        label = f"{start} - {end}"           # plain ASCII hyphen, no encoding issues
        parts.append(
            f"SELECT {i} AS period_num, '{label}' AS period_label, "
            f"'{start}'::timestamp AS p_start, '{end} 23:59:59'::timestamp AS p_end"
        )
    return "\n    UNION ALL\n    ".join(parts)


def get_team_spend_by_periods(
    team_id: str, periods: list[tuple[str, str]]
) -> tuple[list[dict], list[dict]]:
    """Return (summary_rows, model_rows) for a team across periods."""
    cte = _build_periods_cte(periods)

    summary_sql = f"""
WITH periods AS (
    {cte}
)
SELECT
    p.period_label,
    COALESCE(SUM(s.spend), 0)::numeric(12,4) AS total_spend,
    COALESCE(COUNT(s.request_id), 0) AS requests,
    COALESCE(SUM(s.total_tokens), 0)::bigint AS total_tokens,
    COALESCE(SUM(s.prompt_tokens), 0)::bigint AS prompt_tokens,
    COALESCE(SUM(s.completion_tokens), 0)::bigint AS completion_tokens
FROM periods p
LEFT JOIN "LiteLLM_SpendLogs" s
    ON s.team_id = '{team_id}'
    AND s."startTime" >= p.p_start
    AND s."startTime" <= p.p_end
GROUP BY p.period_num, p.period_label
ORDER BY p.period_num;
"""

    model_sql = f"""
WITH periods AS (
    {cte}
)
SELECT
    p.period_label,
    COALESCE(s.model, 'N/A') AS model,
    COALESCE(SUM(s.spend), 0)::numeric(12,4) AS spend,
    COUNT(s.request_id) AS requests,
    COALESCE(SUM(s.total_tokens), 0)::bigint AS tokens
FROM periods p
LEFT JOIN "LiteLLM_SpendLogs" s
    ON s.team_id = '{team_id}'
    AND s."startTime" >= p.p_start
    AND s."startTime" <= p.p_end
GROUP BY p.period_num, p.period_label, s.model
ORDER BY p.period_num, spend DESC;
"""

    summary_rows = _parse_rows(run_psql(summary_sql), [
        "period_label", "total_spend", "requests", "total_tokens",
        "prompt_tokens", "completion_tokens",
    ])
    model_rows = _parse_rows(run_psql(model_sql), [
        "period_label", "model", "spend", "requests", "tokens",
    ])
    return summary_rows, model_rows


def get_active_periods(team_id: str) -> list[tuple[str, str]]:
    """Discover months with spend > 0; return (first_day, last_day) pairs."""
    sql = f"""
SELECT to_char("startTime", 'YYYY-MM') AS month,
       MIN("startTime"::date)::text AS first_day,
       MAX("startTime"::date)::text AS last_day,
       SUM(spend)::numeric(12,4) AS spend
FROM "LiteLLM_SpendLogs"
WHERE team_id = '{team_id}'
  AND spend > 0
GROUP BY month
ORDER BY month;
"""
    periods = []
    for line in run_psql(sql).strip().split("\n"):
        if not line.strip():
            continue
        parts = [p.strip() for p in line.split("|")]
        if len(parts) >= 3 and parts[0]:
            periods.append((parts[1], parts[2]))
    return periods


# ---------------------------------------------------------------------------
# Parsing helpers
# ---------------------------------------------------------------------------

def _parse_rows(output: str, columns: list[str]) -> list[dict]:
    """Parse pipe-delimited psql output into list of dicts."""
    rows = []
    for line in output.strip().split("\n"):
        line = line.strip()
        if not line:
            continue
        parts = line.split("|")
        if len(parts) < len(columns):
            continue
        rows.append({col: parts[i].strip() if i < len(parts) else ""
                     for i, col in enumerate(columns)})
    return rows


# ---------------------------------------------------------------------------
# Excel report generation
# ---------------------------------------------------------------------------

def create_excel_report(
    team_name: str,
    summary_rows: list[dict],
    model_rows: list[dict],
    output_path: str,
) -> str:
    """Create formatted two-sheet Excel workbook."""
    wb = openpyxl.Workbook()

    # -- Sheet 1: Summary --
    ws = wb.active
    ws.title = "Summary"

    ws.merge_cells("A1:F1")
    ws["A1"] = f"LiteLLM Spend Report - {team_name}"
    ws["A1"].font = Font(name="Calibri", bold=True, size=14, color="2F5496")
    ws["A1"].alignment = Alignment(horizontal="center")

    ws.merge_cells("A2:F2")
    ws["A2"] = f"Generated: {datetime.now().strftime('%d.%m.%Y %H:%M:%S')}"
    ws["A2"].font = Font(name="Calibri", size=9, color="808080")
    ws["A2"].alignment = Alignment(horizontal="center")

    headers = ["Period", "Spend ($)", "Requests", "Total Tokens", "Prompt Tokens", "Completion Tokens"]
    for ci, h in enumerate(headers, 1):
        cell = ws.cell(row=4, column=ci, value=h)
        cell.font = HEADER_FONT
        cell.fill = HEADER_FILL
        cell.alignment = Alignment(horizontal="center")
        cell.border = THIN_BORDER

    totals = [0.0, 0, 0, 0, 0]
    for ri, rd in enumerate(summary_rows, 5):
        vals = [
            rd.get("period_label", ""),
            float(rd.get("total_spend", "0") or "0"),
            int(rd.get("requests", "0") or "0"),
            int(rd.get("total_tokens", "0") or "0"),
            int(rd.get("prompt_tokens", "0") or "0"),
            int(rd.get("completion_tokens", "0") or "0"),
        ]
        for i, v in enumerate(vals):
            if i > 0:  # skip label, accumulate numeric columns
                totals[i - 1] += v
            cell = ws.cell(row=ri, column=i + 1, value=v)
            cell.border = THIN_BORDER
            cell.alignment = Alignment(horizontal="center")
            if i == 1:      # spend
                cell.number_format = DOLLAR_FORMAT
            elif i >= 2:    # counts
                cell.number_format = INT_FORMAT

    tr = len(summary_rows) + 5
    for ci, v in enumerate(["TOTAL"] + totals, 1):
        cell = ws.cell(row=tr, column=ci, value=v)
        cell.font = TOTAL_FONT
        cell.border = THIN_BORDER
        cell.alignment = Alignment(horizontal="center")
        if ci == 2:
            cell.number_format = DOLLAR_FORMAT
        elif ci >= 3:
            cell.number_format = INT_FORMAT

    for i, w in enumerate([30, 14, 12, 16, 16, 20], 1):
        ws.column_dimensions[get_column_letter(i)].width = w

    # -- Sheet 2: By Model --
    ws2 = wb.create_sheet("By Model")
    ws2.merge_cells("A1:E1")
    ws2["A1"] = f"Spend by Model - {team_name}"
    ws2["A1"].font = Font(name="Calibri", bold=True, size=14, color="2F5496")
    ws2["A1"].alignment = Alignment(horizontal="center")

    for ci, h in enumerate(["Period", "Model", "Spend ($)", "Requests", "Tokens"], 1):
        cell = ws2.cell(row=3, column=ci, value=h)
        cell.font = HEADER_FONT
        cell.fill = HEADER_FILL
        cell.alignment = Alignment(horizontal="center")
        cell.border = THIN_BORDER

    model_total = 0.0
    for ri, rd in enumerate(model_rows, 4):
        spend = float(rd.get("spend", "0") or "0")
        model_total += spend
        for ci, v in enumerate([
            rd.get("period_label", ""),
            rd.get("model", "N/A"),
            spend,
            int(rd.get("requests", "0") or "0"),
            int(rd.get("tokens", "0") or "0"),
        ], 1):
            cell = ws2.cell(row=ri, column=ci, value=v)
            cell.border = THIN_BORDER
            cell.alignment = Alignment(horizontal="center")
            if ci == 3:
                cell.number_format = DOLLAR_FORMAT
            elif ci >= 4:
                cell.number_format = INT_FORMAT

    mlr = len(model_rows) + 4
    for ci, v in enumerate(["TOTAL", "", model_total, "", ""], 1):
        cell = ws2.cell(row=mlr, column=ci, value=v)
        cell.font = TOTAL_FONT
        cell.border = THIN_BORDER
        cell.alignment = Alignment(horizontal="center")
        if ci == 3:
            cell.number_format = DOLLAR_FORMAT

    for i, w in enumerate([30, 22, 14, 12, 16], 1):
        ws2.column_dimensions[get_column_letter(i)].width = w

    wb.save(output_path)
    return output_path


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def main() -> None:
    _init_config()

    parser = argparse.ArgumentParser(
        description="Query LiteLLM spend via SSH and output Excel report."
    )
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument(
        "--list-teams", action="store_true",
        help="List all teams and their total spend"
    )
    group.add_argument(
        "--team-alias", type=str,
        help="Team alias to query (case-insensitive substring match)"
    )
    group.add_argument(
        "--team-id", type=str,
        help="Team UUID to query (exact match)"
    )
    group.add_argument(
        "--key-alias", type=str,
        help="API key alias to query (fuzzy match)"
    )
    parser.add_argument(
        "--periods", type=str, default=None,
        help='JSON array of [start,end] pairs. Prefer --periods-file.'
    )
    parser.add_argument(
        "--periods-file", type=str, default=None,
        help="JSON file with array of [start,end] pairs"
    )
    parser.add_argument(
        "--output", type=str, default=None,
        help="Output Excel path (default: %%TEMP%%\\opencode\\litellm_spend_<team>_<ts>.xlsx)"
    )
    args = parser.parse_args()

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    # --list-teams
    if args.list_teams:
        teams = list_teams()
        if not teams:
            print("No teams found or API unreachable.", file=sys.stderr)
            sys.exit(1)
        print(f"\n{'Team Alias':<35} {'Team ID':<40} {'Spend ($)':>12} {'Keys':>5}")
        print("-" * 100)
        for t in teams:
            alias = t.get("team_alias", "N/A")
            tid = t.get("team_id", "")
            spend = float(t.get("spend", 0) or 0)
            n_keys = len(t.get("keys", []))
            print(f"{alias:<35} {tid:<40} {spend:>12.4f} {n_keys:>5}")
        print()
        return

    # Resolve team_id
    team_id: str = ""
    team_name: str = ""

    if args.team_id:
        team_id = args.team_id
        for t in list_teams():
            if t.get("team_id") == team_id:
                team_name = t.get("team_alias", team_id)
                break
        team_name = team_name or team_id

    elif args.team_alias:
        team = find_team(args.team_alias)
        if not team:
            print(f"Team matching '{args.team_alias}' not found.", file=sys.stderr)
            sys.exit(1)
        team_id = team["team_id"]
        team_name = team["team_alias"]

    elif args.key_alias:
        key_info = find_key_info(args.key_alias)
        if not key_info:
            print(f"Key matching '{args.key_alias}' not found.", file=sys.stderr)
            sys.exit(1)
        team_id = key_info.get("team_id") or ""
        team_name = key_info.get("key_alias", args.key_alias)
        if not team_id:
            print(f"Key '{team_name}' has no team_id assigned.", file=sys.stderr)
            sys.exit(1)

    if not team_id:
        print("Could not resolve team_id.", file=sys.stderr)
        sys.exit(1)

    print(f"Team: {team_name} ({team_id})")

    # Resolve periods
    if args.periods_file:
        with open(args.periods_file, "r", encoding="utf-8-sig") as f:
            periods = [(p[0], p[1]) for p in json.load(f)]
    elif args.periods:
        periods = [(p[0], p[1]) for p in json.loads(args.periods)]
    else:
        print("Auto-discovering active months...")
        periods = get_active_periods(team_id)
        if not periods:
            print("No spend activity found for this team.", file=sys.stderr)
            sys.exit(1)
        print(f"Found {len(periods)} month(s) with activity.")

    # Query
    print("Querying PostgreSQL...")
    summary_rows, model_rows = get_team_spend_by_periods(team_id, periods)

    if not summary_rows and not model_rows:
        print("No data returned from query.", file=sys.stderr)
        sys.exit(1)

    # Output
    if args.output:
        output_path = args.output
    else:
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        output_path = str(OUTPUT_DIR / f"litellm_spend_{team_name}_{ts}.xlsx")

    path = create_excel_report(team_name, summary_rows, model_rows, output_path)
    print(f"\nReport saved: {path}")
    os.startfile(path)
    print("Opened in Excel.")


if __name__ == "__main__":
    main()
