#!/usr/bin/env python3
"""Run commands on a managed server over SSH.

Credentials are read from ``secrets/<server>.env`` at runtime and are never
printed, logged or echoed. This replaces the old single-server
``ssh_trendkey.py`` script: the target server is now selected by its alias.

Usage:
    python tools/ssh.py <server> "uptime"       # run one remote command
    python tools/ssh.py <server> -c "df -h"     # command via explicit flag
    python tools/ssh.py <server> --batch run.sh # run a local script over ONE connection
    python tools/ssh.py <server> --shell        # interactive shell
    python tools/ssh.py <server> --check        # show which env keys are present
    python tools/ssh.py --list                  # list known servers

Quote the remote command when it contains spaces (shell-style): the command is
passed to the remote shell verbatim. Flags may appear before or after <server>.

Connection discipline: each invocation opens a new SSH connection. To avoid
"storming" a server (UFW `limit`, fail2ban, MaxStartups -> false blocks; see the
global rule "Remote Server Access -- Reuse, Don't Storm"), batch many operations
into ONE invocation (``--batch`` runs a whole local script over a single session;
``-c`` piped stdin works too). Use OpenSSH multiplexing
(`ControlMaster`/`ControlPersist`) on clients that support it (Linux/macOS).
"""

from __future__ import annotations

import argparse
import os
import sys

# Make ``common`` importable when the script is run directly (``python
# tools/ssh.py``) rather than as a module (``python -m tools.ssh``).
_REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)

from common import env as envlib  # noqa: E402


def connect(env: dict[str, str]):
    """Open a password-authenticated SSH connection from parsed env values.

    ``paramiko`` is imported lazily so ``--help``/``--check``/``--list`` work
    even before the dependency is installed.
    """
    import paramiko  # deferred: only needed when actually connecting

    client = paramiko.SSHClient()
    client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    client.connect(
        hostname=env["SSH_HOST"],
        port=int(env.get("SSH_PORT") or 22),
        username=env["SSH_USER"],
        password=env["SSH_PASSWORD"],
        look_for_keys=False,
        allow_agent=False,
        timeout=int(env.get("SSH_TIMEOUT") or 15),
    )
    return client


def _pump(chan) -> int:
    """Stream a channel's stdout/stderr to the local streams; return exit code."""
    out = sys.stdout.buffer
    err = sys.stderr.buffer

    while not chan.exit_status_ready():
        if chan.recv_ready():
            data = chan.recv(4096)
            if data:
                out.write(data)
                out.flush()
        if chan.recv_stderr_ready():
            data = chan.recv_stderr(4096)
            if data:
                err.write(data)
                err.flush()

    # Drain anything left in the buffers after the remote process exited.
    for stream, buf in ((chan.recv, out), (chan.recv_stderr, err)):
        while True:
            data = stream(4096)
            if not data:
                break
            buf.write(data)
            buf.flush()

    return chan.recv_exit_status()


def run_command(client, command: str) -> int:
    """Run a single remote command, streaming stdout/stderr; return exit code."""
    chan = client.get_transport().open_session()
    chan.exec_command(command)
    return _pump(chan)


def run_script(client, script_text: str) -> int:
    """Run a local shell script remotely over ONE session (``bash -s``).

    This is the batch path: many remote commands execute inside a single SSH
    connection instead of one connection per command (see the global rule
    "Remote Server Access -- Reuse, Don't Storm"). Output is streamed back.
    """
    chan = client.get_transport().open_session()
    chan.exec_command("bash -s")
    chan.sendall(script_text.encode("utf-8"))
    chan.shutdown_write()
    return _pump(chan)


def interactive_shell(client) -> None:
    """Open an interactive shell (best-effort on Windows).

    Remote output is relayed to stdout; local input is read line-by-line. On
    Windows this is a plain line-buffered session (not a raw TTY), so full-screen
    programs such as ``vim`` or ``top`` will not behave like a real terminal.
    """
    import threading

    chan = client.invoke_shell()

    def _reader() -> None:
        while True:
            data = chan.recv(4096)
            if not data:
                break
            sys.stdout.buffer.write(data)
            sys.stdout.buffer.flush()

    reader = threading.Thread(target=_reader, daemon=True)
    reader.start()

    print("Connected. Type 'exit' or press Ctrl+C to quit.", file=sys.stderr)
    try:
        while True:
            line = input()
            chan.send(line + "\n")
    except (EOFError, KeyboardInterrupt):
        pass
    finally:
        chan.close()


def build_parser() -> argparse.ArgumentParser:
    """Construct the command-line parser (kept separate for testability)."""
    parser = argparse.ArgumentParser(
        prog="ssh.py",
        description="Run a command on a managed server via SSH (reads secrets/<server>.env).",
    )
    parser.add_argument(
        "server",
        nargs="?",
        help="server alias (folder under servers/, e.g. 'trendkey')",
    )
    parser.add_argument(
        "command",
        nargs="?",
        help="remote command to run; quote it if it contains spaces",
    )
    parser.add_argument(
        "-c", "--command",
        dest="command_flag",
        metavar="CMD",
        help="remote command as a single string (alternative to the positional)",
    )
    parser.add_argument(
        "--shell",
        action="store_true",
        help="open an interactive shell instead of running a command",
    )
    parser.add_argument(
        "--batch",
        metavar="SCRIPT",
        help="run a local shell script on the server over a single connection (bash -s)",
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="print which secrets/<server>.env keys are present (values hidden) and exit",
    )
    parser.add_argument(
        "-l", "--list",
        action="store_true",
        help="list described servers and whether credentials are present",
    )
    return parser


def _cmd_list() -> int:
    """Print every described server and whether it has a credentials file."""
    servers = envlib.list_servers()
    if not servers:
        print(f"No servers found in {envlib.servers_dir()}")
        return 0
    for server in servers:
        state = "env" if envlib.has_secrets(server) else "no-env"
        print(f"{server}\t{state}")
    return 0


def _cmd_check(server: str) -> int:
    """Print the credential keys for ``server`` with their values hidden."""
    path = envlib.env_path(server)
    try:
        env = envlib.load_env(path)
    except envlib.ServerEnvError as exc:
        print(str(exc), file=sys.stderr)
        return 1
    print(f"Loaded {path} keys (values hidden):")
    for key in sorted(env):
        print(f"  {key} = {'<set>' if env[key] else '<empty>'}")
    try:
        envlib.validate_ssh(env)
    except envlib.ServerEnvError as exc:
        print(f"WARNING: {exc}", file=sys.stderr)
        return 1
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.list:
        return _cmd_list()

    if not args.server:
        parser.error("a server alias is required (or use --list)")

    try:
        envlib.validate_alias(args.server)
    except envlib.ServerEnvError as exc:
        print(str(exc), file=sys.stderr)
        return 2

    if args.check:
        return _cmd_check(args.server)

    try:
        env = envlib.load_env(envlib.env_path(args.server))
        envlib.validate_ssh(env)
    except envlib.ServerEnvError as exc:
        print(str(exc), file=sys.stderr)
        return 1

    if args.batch:
        try:
            with open(args.batch, "r", encoding="utf-8") as fh:
                script_text = fh.read()
        except OSError as exc:
            print(f"Cannot read script: {exc}", file=sys.stderr)
            return 1
        client = connect(env)
        try:
            return run_script(client, script_text)
        finally:
            client.close()

    command = args.command_flag or args.command or ""

    client = connect(env)
    try:
        if args.shell or not command:
            interactive_shell(client)
            return 0
        return run_command(client, command)
    finally:
        client.close()


if __name__ == "__main__":
    sys.exit(main())
