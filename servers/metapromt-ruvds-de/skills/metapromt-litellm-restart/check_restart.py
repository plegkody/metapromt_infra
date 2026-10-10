#!/usr/bin/env python3
"""
litellm-restart skill — check LiteLLM embedding health + error log stats,
restart the LiteLLM container automatically if embeddings are broken.

Flow (single command, everything runs on the server over SSH):
  1. Snapshot: litellm version + container uptime/status.
  2. Log stats: count embedding requests (success / failure) in the last
     ERROR_WINDOW_MINUTES from LiteLLM_SpendLogs in PostgreSQL.
  3. Probe: send a real POST /v1/embeddings (model from .env), retry up to
     MAX_ATTEMPTS times with ATTEMPT_DELAY between them.
  4. Restart: if every probe failed, restart the container (default, no
     confirmation) and poll until the endpoint recovers — UNLESS --no-restart
     is passed, in which case it reports and waits for confirmation.

The master key is read from the server's own /srv/litellm/.env and passed to
the HTTP call via Python urllib — never through a shell command line. SQL is
run via `psql -w` (reads ~/.pgpass, never prompts), using list-arg subprocess
so no quoting/escaping bugs.

Usage (from Windows, PowerShell):
    python check_restart.py                 # full check, auto-restart if broken
    python check_restart.py --no-restart    # check only, wait for confirmation
    python check_restart.py --force-restart # restart unconditionally
    python check_restart.py --attempts 2 --window 30
"""
import argparse
import base64
import io
import json
import os
import shutil
import subprocess
import sys

# Force UTF-8 output — Windows code page chokes on Unicode otherwise.
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

SKILL_DIR = os.path.dirname(os.path.abspath(__file__))


def load_env(path):
    """Read KEY=VALUE pairs from the skill's .env file (comments ignored)."""
    env = {}
    try:
        with open(path, encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                key, _, val = line.partition("=")
                env[key.strip()] = val.strip()
    except OSError:
        pass
    return env


ENV = load_env(os.path.join(SKILL_DIR, ".env"))
SSH_HOST = ENV.get("LITELLM_SSH_HOST", "ruvds-de")
SSH_ARGS = ["ssh", "-o", "RequestTTY=no", "-o", "RemoteCommand=none", SSH_HOST]

# Server-side collector. Runs on the ruvds-de host via python3. Tuning
# parameters are injected as a JSON blob at the `__CONFIG_JSON__` placeholder
# (simple token replace avoids str.format() brace collisions with the dict
# literals below). The whole script is base64-encoded here and piped to
# python3 on the server — the only reliable way to pass a multi-line script
# through SSH from PowerShell.
COLLECTOR = r'''
import json, os, subprocess, time, urllib.request, urllib.error

CONFIG = json.loads('__CONFIG_JSON__')
MODEL = CONFIG["model"]
MAX_ATTEMPTS = CONFIG["max_attempts"]
ATTEMPT_DELAY = CONFIG["attempt_delay"]
READY_TIMEOUT = CONFIG["ready_timeout"]
READY_POLL = CONFIG["ready_poll"]
FORCE_RESTART = CONFIG["force_restart"]
AUTO_RESTART = CONFIG["auto_restart"]
WINDOW_MINUTES = CONFIG["error_window_minutes"]

PSQL = ["psql", "-w", "-h", "127.0.0.1", "-p", "5432", "-U", "plegkody",
        "-d", "litellm_db", "-t", "-A", "-c"]


def sh(cmd, timeout=180):
    try:
        r = subprocess.run(cmd, shell=True, capture_output=True, text=True,
                           timeout=timeout)
        return (r.stdout or "").strip()
    except subprocess.TimeoutExpired:
        return "TIMEOUT"


def psql(sql):
    try:
        r = subprocess.run(PSQL + [sql], capture_output=True, text=True,
                           timeout=60)
        return (r.stdout or "").strip()
    except Exception as e:
        return "ERROR: %s" % e


def master_key():
    return sh("grep '^LITELLM_MASTER_KEY=' /srv/litellm/.env | cut -d= -f2-")


def container_status():
    return sh("docker ps --filter name=litellm-litellm-1 --format '{{.Status}}'")


def litellm_version():
    return sh("docker exec litellm-litellm-1 pip show litellm 2>/dev/null "
              "| sed -n 's/^Version: //p'") or "n/a"


def _q(s):
    return s.replace("'", "''")


def log_stats():
    like = "%" + _q(MODEL) + "%"
    sql = ("SELECT COUNT(*)::int, "
           "COUNT(*) FILTER (WHERE status='success')::int, "
           "COUNT(*) FILTER (WHERE status='failure')::int "
           "FROM \"LiteLLM_SpendLogs\" "
           "WHERE model ILIKE '%s' AND \"startTime\" > now() - interval '%d minutes';"
           % (like, WINDOW_MINUTES))
    out = psql(sql)
    if out.startswith("ERROR"):
        return {"error": out}
    parts = out.split("|")
    try:
        total, ok, fail = int(parts[0]), int(parts[1]), int(parts[2])
    except (ValueError, IndexError):
        total, ok, fail = 0, 0, 0
    last_sql = ("SELECT to_char(MAX(\"startTime\"), 'YYYY-MM-DD HH24:MI:SS') "
                "FROM \"LiteLLM_SpendLogs\" "
                "WHERE model ILIKE '%s' AND status='failure';" % like)
    last_fail = psql(last_sql)
    return {"total": total, "ok": ok, "fail": fail,
            "last_failure": "" if last_fail.startswith("ERROR") else last_fail}


def test_embedding():
    mk = master_key()
    req = urllib.request.Request(
        "http://127.0.0.1:4000/v1/embeddings",
        data=json.dumps({"model": MODEL, "input": "healthcheck"}).encode("utf-8"),
        headers={"Authorization": "Bearer " + mk,
                 "Content-Type": "application/json"},
        method="POST",
    )
    t0 = time.time()
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            status = resp.status
            body = resp.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        status = e.code
        body = e.read().decode("utf-8", "replace")
    except Exception as e:
        return {"ok": False, "time": round(time.time() - t0, 2),
                "http": 0, "detail": "connection_error: %s" % e}
    return {"ok": status == 200, "time": round(time.time() - t0, 2),
            "http": status, "detail": body[:300]}


def restart_litellm():
    t0 = time.time()
    sh("cd /srv/litellm && docker compose restart litellm", timeout=180)
    return round(time.time() - t0, 2)


def wait_ready():
    t0 = time.time()
    last = None
    while True:
        last = test_embedding()
        if last["ok"]:
            return True, round(time.time() - t0, 2), last
        if time.time() - t0 > READY_TIMEOUT:
            return False, round(time.time() - t0, 2), last
        time.sleep(READY_POLL)


result = {
    "hostname": sh("hostname"),
    "model": MODEL,
    "litellm_version": litellm_version(),
    "container_status_before": container_status(),
    "error_window_minutes": WINDOW_MINUTES,
    "log_stats": log_stats(),
    "attempts": [],
    "broken": False,
    "auto_restart": AUTO_RESTART,
    "restarted": False,
    "final_ok": False,
}

# 1) health probe with retries (skipped when force-restarting)
ok = False
if not FORCE_RESTART:
    for i in range(MAX_ATTEMPTS):
        r = test_embedding()
        r["attempt"] = i + 1
        result["attempts"].append(r)
        if r["ok"]:
            ok = True
            break
        if i < MAX_ATTEMPTS - 1:
            time.sleep(ATTEMPT_DELAY)

broken = (not FORCE_RESTART) and (not ok)
result["broken"] = broken

# 2) restart if needed (or forced)
if FORCE_RESTART or broken:
    if AUTO_RESTART:
        result["restarted"] = True
        result["restart_cmd_time"] = restart_litellm()
        ready, ready_time, last = wait_ready()
        result["ready_time"] = ready_time
        result["final_ok"] = ready
        result["final_http"] = last["http"] if last else 0
        result["final_time"] = last["time"] if last else 0.0
        result["final_detail"] = (last["detail"] if last else "")
    else:
        # auto-restart disabled — report and wait for confirmation
        result["restarted"] = False
        result["final_ok"] = False
        result["final_http"] = result["attempts"][-1]["http"]
        result["final_time"] = result["attempts"][-1]["time"]
        result["final_detail"] = result["attempts"][-1]["detail"]
else:
    result["final_ok"] = True
    result["final_time"] = result["attempts"][-1]["time"]

result["container_status_after"] = container_status()
print(json.dumps(result))
'''

# ---- rendering ----
RED, GREEN, YELLOW, CYAN, WHITE = 31, 32, 33, 36, 37


def _c(code, text):
    return "\033[{}m{}\033[0m".format(code, text)


def _dot(code):
    return _c(code, "\u25cf")


def main():
    parser = argparse.ArgumentParser(description="Check LiteLLM embeddings + error log, restart if broken.")
    parser.add_argument("--force-restart", action="store_true",
                        help="restart LiteLLM even if embeddings are healthy")
    parser.add_argument("--no-restart", action="store_true",
                        help="never restart; only check and report (wait for confirmation)")
    parser.add_argument("--attempts", type=int, help="override MAX_ATTEMPTS from .env")
    parser.add_argument("--window", type=int, help="override ERROR_WINDOW_MINUTES from .env")
    args = parser.parse_args()

    config = {
        "model": ENV.get("EMBEDDING_MODEL", "text-embedding-3-large"),
        "max_attempts": args.attempts or int(ENV.get("MAX_ATTEMPTS", "3")),
        "attempt_delay": int(ENV.get("ATTEMPT_DELAY", "5")),
        "ready_timeout": int(ENV.get("RESTART_READY_TIMEOUT", "120")),
        "ready_poll": int(ENV.get("READY_POLL_INTERVAL", "3")),
        "force_restart": args.force_restart,
        # --force-restart overrides --no-restart (a forced restart is explicit).
        "auto_restart": (not args.no_restart) or args.force_restart,
        "error_window_minutes": args.window or int(ENV.get("ERROR_WINDOW_MINUTES", "60")),
    }

    collector = COLLECTOR.replace("__CONFIG_JSON__", json.dumps(config))
    b64 = base64.b64encode(collector.encode("utf-8")).decode("ascii")
    remote = "echo '{}' | base64 -d | python3".format(b64)
    proc = subprocess.run(SSH_ARGS + [remote], capture_output=True, text=True)

    if proc.returncode != 0 or not proc.stdout.strip():
        print(_c(RED, "SSH collection failed:"))
        print(proc.stderr or "no output")
        sys.exit(1)

    try:
        data = json.loads(proc.stdout.strip().splitlines()[-1])
    except (ValueError, IndexError):
        print(_c(RED, "Could not parse server response:"))
        print(proc.stdout[:2000])
        sys.exit(1)

    w = shutil.get_terminal_size().columns
    print()
    print("=" * min(w, 72))
    print("  LiteLLM embedding check  |  {}  |  model: {}".format(
        data["hostname"], data["model"]))
    print("  litellm {}  |  container before: {}".format(
        data["litellm_version"], data["container_status_before"]))
    print("=" * min(w, 72))
    print()

    # --- error log stats ---
    ls = data["log_stats"]
    print("  Embedding requests (last {} min)".format(data["error_window_minutes"]))
    print("  " + "\u2500" * 60)
    if "error" in ls:
        print("  {} log stats unavailable: {}".format(_dot(RED), ls["error"]))
    else:
        total, ok, fail = ls["total"], ls["ok"], ls["fail"]
        print("  total: {}   success: {}   failure: {}".format(total, ok, fail))
        if fail > 0:
            print("  {} {} failures in the last {} min".format(
                _dot(RED), fail, data["error_window_minutes"]))
            if ls["last_failure"]:
                print("    last failure at {}".format(ls["last_failure"]))
        else:
            print("  {} no failures in the last {} min".format(
                _dot(GREEN), data["error_window_minutes"]))
    print()

    # --- probe results ---
    if data["restarted"]:
        print("  Health probe")
        print("  " + "\u2500" * 60)
        for a in data["attempts"]:
            code = GREEN if a["ok"] else RED
            print("  {} attempt {}: HTTP {} ({:.1f}s)".format(
                _dot(code), a["attempt"], a["http"], a["time"]))
        if not data["attempts"]:
            print("  (force-restart: health check skipped)")
        print()
        print("  Restart")
        print("  " + "\u2500" * 60)
        print("  {} docker compose restart took {:.1f}s".format(
            _dot(YELLOW), data["restart_cmd_time"]))
        print("  {} ready again after {:.1f}s".format(
            _dot(YELLOW), data["ready_time"]))
        print()
        if data["final_ok"]:
            print("  {} recovered: embedding HTTP {} ({:.1f}s)".format(
                _dot(GREEN), data["final_http"], data["final_time"]))
        else:
            print("  {} STILL FAILING after restart (HTTP {})".format(
                _dot(RED), data["final_http"]))
            print("    {}".format(data.get("final_detail", "")[:300]))
        print("  container after: {}".format(data["container_status_after"]))
    elif data["broken"] and not data["auto_restart"]:
        print("  Health probe")
        print("  " + "\u2500" * 60)
        for a in data["attempts"]:
            code = GREEN if a["ok"] else RED
            print("  {} attempt {}: HTTP {} ({:.1f}s)".format(
                _dot(code), a["attempt"], a["http"], a["time"]))
        print()
        print("  {} embeddings BROKEN (all {} probes failed)".format(
            _dot(RED), len(data["attempts"])))
        print("  {} AUTO-RESTART DISABLED (--no-restart) — waiting for confirmation".format(
            _dot(YELLOW)))
    else:
        last = data["attempts"][-1]
        print("  Health probe")
        print("  " + "\u2500" * 60)
        print("  {} embedding OK on attempt {}/{} (HTTP {}, {:.1f}s)".format(
            _dot(GREEN), last["attempt"], len(data["attempts"]),
            last["http"], last["time"]))
        print("  {} no restart needed".format(_dot(GREEN)))

    print()
    sys.stdout.flush()


if __name__ == "__main__":
    main()
