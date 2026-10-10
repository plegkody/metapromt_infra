#!/usr/bin/env python3
"""Manage per-server credential files under ``secrets/``.

This is the safe way to create, inspect and update ``secrets/<server>.env``
without ever printing secret values into a shell, a log or the agent's context.

Usage:
    python tools/env.py list                      # servers + credential state
    python tools/env.py show <server>             # list keys (values hidden)
    python tools/env.py check <server>            # validate required SSH keys
    python tools/env.py path <server>             # print the secrets file path
    python tools/env.py init <server> [--force]   # copy env.example -> secrets
    python tools/env.py set <server> KEY          # set KEY, value read from stdin

Examples:
    python tools/env.py init trendkey
    echo "s3cr3t" | python tools/env.py set trendkey SSH_PASSWORD
"""

from __future__ import annotations

import argparse
import os
import sys

# Make ``common`` importable when run directly (``python tools/env.py``).
_REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)

from common import env as envlib  # noqa: E402


def build_parser() -> argparse.ArgumentParser:
    """Construct the sub-command parser (kept separate for testability)."""
    parser = argparse.ArgumentParser(
        prog="env.py",
        description="Read and write per-server credential files (secrets/<server>.env).",
    )
    sub = parser.add_subparsers(dest="action", required=True)

    sub.add_parser("list", help="list described servers and credential state")

    for name, help_text in (
        ("show", "list keys of a server's credentials (values hidden)"),
        ("check", "validate that all required SSH keys are present"),
        ("path", "print the absolute path of a server's credentials file"),
    ):
        p = sub.add_parser(name, help=help_text)
        p.add_argument("server", help="server alias")

    p_init = sub.add_parser("init", help="create secrets/<server>.env from env.example")
    p_init.add_argument("server", help="server alias")
    p_init.add_argument("--force", action="store_true", help="overwrite an existing file")

    p_set = sub.add_parser("set", help="set a key; the value is read from stdin")
    p_set.add_argument("server", help="server alias")
    p_set.add_argument("key", help="credential key, e.g. SSH_PASSWORD")

    return parser


def _cmd_list() -> int:
    servers = envlib.list_servers()
    if not servers:
        print(f"No servers found in {envlib.servers_dir()}")
        return 0
    for server in servers:
        state = "env" if envlib.has_secrets(server) else "no-env"
        print(f"{server}\t{state}")
    return 0


def _cmd_show(server: str) -> int:
    path = envlib.env_path(server)
    try:
        env = envlib.load_env(path)
    except envlib.ServerEnvError as exc:
        print(str(exc), file=sys.stderr)
        return 1
    print(f"Keys in {path} (values hidden):")
    for key in env:
        print(f"  {key} = {'<set>' if env[key] else '<empty>'}")
    return 0


def _cmd_check(server: str) -> int:
    try:
        env = envlib.load_env(envlib.env_path(server))
        envlib.validate_ssh(env)
    except envlib.ServerEnvError as exc:
        print(f"FAIL: {exc}", file=sys.stderr)
        return 1
    print(f"OK: {server} has all required SSH keys ({', '.join(envlib.SSH_REQUIRED_KEYS)})")
    return 0


def _cmd_path(server: str) -> int:
    print(envlib.env_path(server))
    return 0


def _cmd_init(server: str, force: bool) -> int:
    try:
        path = envlib.init_from_example(server, overwrite=force)
    except envlib.ServerEnvError as exc:
        print(str(exc), file=sys.stderr)
        return 1
    print(f"Created {path} from template. Fill in the real values next.")
    return 0


def _cmd_set(server: str, key: str) -> int:
    # The value is read from stdin so it never appears in the command line,
    # shell history or process list.
    value = sys.stdin.readline().rstrip("\r\n")
    if not value:
        print("No value received on stdin.", file=sys.stderr)
        return 1
    try:
        path = envlib.set_key(server, key, value)
    except envlib.ServerEnvError as exc:
        print(str(exc), file=sys.stderr)
        return 1
    print(f"Updated {key} in {path}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    try:
        if args.action == "list":
            return _cmd_list()
        if args.action == "show":
            return _cmd_show(args.server)
        if args.action == "check":
            return _cmd_check(args.server)
        if args.action == "path":
            return _cmd_path(args.server)
        if args.action == "init":
            return _cmd_init(args.server, args.force)
        if args.action == "set":
            return _cmd_set(args.server, args.key)
    except envlib.ServerEnvError as exc:
        print(str(exc), file=sys.stderr)
        return 1

    parser.error(f"Unknown action: {args.action}")
    return 2


if __name__ == "__main__":
    sys.exit(main())
