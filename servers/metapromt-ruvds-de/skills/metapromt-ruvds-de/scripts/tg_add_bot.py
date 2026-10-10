#!/usr/bin/env python3
"""Manage Telegram Proxy bots on the ruvds-de server (add / update / remove).

Runs ON the server as root. Merges a bot into /opt/telegram-gateway/.env
(ALLOWED_BOT_TOKENS + WEBHOOK_ROUTES_JSON), restarts the service, registers the
Telegram webhook, runs a self-test, and writes a secrets summary file.

Idempotency:
  * New bot_id            -> generates path_secret / telegram_secret / gateway_secret.
  * Existing bot_id       -> PRESERVES existing secrets, updates only target_url
                             (so a gateway_secret already shared with the RU backend
                             stays valid). Use --rotate-secrets to force new ones.
  * --remove <bot_id>     -> drops the route from .env (leaves ALLOWED_BOT_TOKENS
                             and the Telegram webhook untouched, since the token may
                             be shared).

Prints ONLY non-secret status to stdout, so it is safe to launch via an agent.

Usage:
    tg_add_bot.py --bot-id <id> --token <token> --target-url <url> \
                  --secrets-out <path> [--rotate-secrets] [--env <path>] \
                  [--public-base <url>]
    tg_add_bot.py --remove <id> [--env <path>]
"""
from __future__ import annotations

import argparse
import json
import secrets
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ENV_DEFAULT = "/opt/telegram-gateway/.env"
PUBLIC_BASE_DEFAULT = "https://proxy.codoproject.ru"
SERVICE = "telegram-gateway"
HEALTH_URL = "http://127.0.0.1:9010/health"
LOCAL_BASE = "http://127.0.0.1:9010"


def get_value(lines: list[str], key: str) -> str | None:
    """Return the raw value of KEY=... from .env lines, or None."""
    for line in lines:
        s = line.strip()
        if s.startswith(key + "="):
            return s[len(key) + 1:]
    return None


def set_value(lines: list[str], key: str, value: str) -> list[str]:
    """Replace KEY=... in place, or append if the key is absent."""
    out: list[str] = []
    found = False
    for line in lines:
        if line.strip().startswith(key + "="):
            out.append(f"{key}={value}")
            found = True
        else:
            out.append(line)
    if not found:
        out.append(f"{key}={value}")
    return out


def write_env(env_path: Path, lines: list[str]) -> None:
    """Atomically write .env preserving owner (tg-gateway) and mode 600."""
    tmp = env_path.parent / (env_path.name + ".tmp")
    tmp.write_text("\n".join(lines) + "\n", encoding="utf-8")
    subprocess.run(["chown", "tg-gateway:tg-gateway", str(tmp)], check=True)
    subprocess.run(["chmod", "600", str(tmp)], check=True)
    tmp.replace(env_path)


def restart_and_health() -> bool:
    """Restart the service and wait for /health to return 200."""
    subprocess.run(["systemctl", "restart", SERVICE], check=True)
    for _ in range(15):
        try:
            with urllib.request.urlopen(HEALTH_URL, timeout=3) as r:
                if r.status == 200:
                    return True
        except Exception:  # noqa: BLE001
            time.sleep(1)
    return False


def post_webhook(bot_id: str, path_secret: str, tg_secret: str | None):
    """POST a fake update to the local webhook endpoint; return HTTP status."""
    url = f"{LOCAL_BASE}/webhook/{bot_id}/{path_secret}"
    body = b'{"update_id":1,"message":{"message_id":1,"text":"selftest"}}'
    req = urllib.request.Request(url, data=body, method="POST")
    req.add_header("content-type", "application/json")
    if tg_secret is not None:
        req.add_header("X-Telegram-Bot-Api-Secret-Token", tg_secret)
    try:
        with urllib.request.urlopen(req, timeout=25) as r:
            return r.status
    except urllib.error.HTTPError as e:
        return e.code
    except Exception as e:  # noqa: BLE001
        return f"ERR:{e.__class__.__name__}"


def load_routes(lines: list[str]) -> dict:
    raw = (get_value(lines, "WEBHOOK_ROUTES_JSON") or "{}").strip() or "{}"
    return json.loads(raw)


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--bot-id")
    p.add_argument("--token")
    p.add_argument("--target-url")
    p.add_argument("--secrets-out")
    p.add_argument("--rotate-secrets", action="store_true")
    p.add_argument("--remove")
    p.add_argument("--env", default=ENV_DEFAULT)
    p.add_argument("--public-base", default=PUBLIC_BASE_DEFAULT)
    args = p.parse_args()

    env_path = Path(args.env)
    lines = env_path.read_text(encoding="utf-8").splitlines()

    # ---- remove mode ----
    if args.remove:
        routes = load_routes(lines)
        existed = routes.pop(args.remove, None) is not None
        lines = set_value(lines, "WEBHOOK_ROUTES_JSON", json.dumps(routes, separators=(",", ":")))
        write_env(env_path, lines)
        ok = restart_and_health()
        print(f"removed: bot_id={args.remove} existed={existed} routes_count={len(routes)} health={'ok' if ok else 'FAIL'}")
        return 0 if ok else 3

    # ---- add / update mode ----
    if not (args.bot_id and args.token and args.target_url and args.secrets_out):
        print("ERROR: --bot-id, --token, --target-url, --secrets-out are required", file=sys.stderr)
        return 2

    tokens = [t for t in (x.strip() for x in (get_value(lines, "ALLOWED_BOT_TOKENS") or "").split(",")) if t]
    if args.token not in tokens:
        tokens.append(args.token)
    lines = set_value(lines, "ALLOWED_BOT_TOKENS", ",".join(tokens))

    try:
        routes = load_routes(lines)
    except json.JSONDecodeError:
        print("ERROR: existing WEBHOOK_ROUTES_JSON is not valid JSON", file=sys.stderr)
        return 2

    existing = routes.get(args.bot_id)
    if existing and not args.rotate_secrets:
        path_secret = existing["path_secret"]
        telegram_secret = existing["telegram_secret"]
        gateway_secret = existing["gateway_secret"]
        action = "updated_target_secrets_preserved"
    else:
        path_secret = secrets.token_urlsafe(24)
        telegram_secret = secrets.token_urlsafe(24)
        gateway_secret = secrets.token_urlsafe(24)
        action = "rotated" if existing else "created"

    routes[args.bot_id] = {
        "path_secret": path_secret,
        "telegram_secret": telegram_secret,
        "target_url": args.target_url,
        "gateway_secret": gateway_secret,
    }
    lines = set_value(lines, "WEBHOOK_ROUTES_JSON", json.dumps(routes, separators=(",", ":")))
    write_env(env_path, lines)
    print(f"env_updated: bot_id={args.bot_id} action={action} allowlist_count={len(tokens)} routes_count={len(routes)}")

    if not restart_and_health():
        print("service_restart: health=FAIL")
        return 3
    print("service_restart: health=ok")

    webhook_url = f"{args.public_base}/webhook/{args.bot_id}/{path_secret}"
    data = urllib.parse.urlencode({
        "url": webhook_url,
        "secret_token": telegram_secret,
        "drop_pending_updates": "true",
    }).encode()
    try:
        with urllib.request.urlopen(f"https://api.telegram.org/bot{args.token}/setWebhook", data=data, timeout=20) as r:
            resp = json.loads(r.read())
    except Exception as e:  # noqa: BLE001
        resp = {"ok": False, "description": f"{e.__class__.__name__}"}
    print(f"setWebhook: ok={resp.get('ok')} desc={resp.get('description')}")

    try:
        with urllib.request.urlopen(f"https://api.telegram.org/bot{args.token}/getWebhookInfo", timeout=20) as r:
            info = json.loads(r.read()).get("result", {})
    except Exception:  # noqa: BLE001
        info = {}
    masked = (info.get("url", "") or "").replace(path_secret, "<path_secret>")
    print(f"webhook_info: url={masked} pending={info.get('pending_update_count')} last_error={info.get('last_error_message')}")

    good = post_webhook(args.bot_id, path_secret, telegram_secret)
    wrong_path = post_webhook(args.bot_id, "wrong-path-secret-000000", telegram_secret)
    wrong_tg = post_webhook(args.bot_id, path_secret, "wrong-telegram-secret-0")
    print(f"selftest: correct={good} wrong_path={wrong_path} wrong_tg_secret={wrong_tg}")

    Path(args.secrets_out).write_text(
        f"# Telegram Proxy - bot secrets ({args.bot_id})\n"
        f"# generated {time.strftime('%Y-%m-%d %H:%M:%S UTC', time.gmtime())}  action={action}\n\n"
        f"bot_id           = {args.bot_id}\n"
        f"token            = {args.token}\n"
        f"target_url       = {args.target_url}\n"
        f"webhook_url      = {webhook_url}\n\n"
        f"path_secret      = {path_secret}\n"
        f"telegram_secret  = {telegram_secret}\n"
        f"gateway_secret   = {gateway_secret}\n\n"
        f"# ---- Prescribe on the RUSSIAN backend ----\n"
        f"# endpoint path : /internal/telegram/{args.bot_id}\n"
        f"# GATEWAY_SECRET: {gateway_secret}\n"
        f"# (backend verifies HMAC of the body with gateway_secret; see verify_gateway_signature)\n",
        encoding="utf-8",
    )
    print(f"secrets_written: {args.secrets_out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
