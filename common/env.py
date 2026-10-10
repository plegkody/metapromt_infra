"""Per-server environment (credentials) access for metapromt_infra.

Every managed server has:

* a description/card folder under ``servers/<server>/`` (committed to git);
* a credentials file ``secrets/<server>.env`` (git-ignored, never committed).

This module is the single entry point for reading and writing those credential
files. Secrets are always read through :func:`load_env` / :func:`read_value`
and never printed, logged or echoed, so raw values never leak into logs or the
agent's context.

The secrets and servers directories can be relocated with the environment
variables ``METAPROMPT_SECRETS_DIR`` and ``METAPROMPT_SERVERS_DIR`` (used by
tests and by setups that keep secrets entirely outside the working tree).
"""

from __future__ import annotations

import os
import re

# Absolute path to the repository root (the parent of this ``common`` package).
REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SERVERS_DIR = os.path.join(REPO_ROOT, "servers")
SECRETS_DIR = os.path.join(REPO_ROOT, "secrets")

# Environment variables that override the default locations.
SECRETS_DIR_ENV = "METAPROMPT_SECRETS_DIR"
SERVERS_DIR_ENV = "METAPROMPT_SERVERS_DIR"

# Keys required to open a password-authenticated SSH session.
SSH_REQUIRED_KEYS = ("SSH_HOST", "SSH_USER", "SSH_PASSWORD")

# A server alias names a folder under ``servers/`` and a file under ``secrets/``.
# The pattern forbids path separators and ``..`` so an alias can never escape
# its directory (path traversal protection).
_ALIAS_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")


class ServerEnvError(Exception):
    """Raised when a per-server environment file is missing or invalid."""


def _override(env_var: str, default: str) -> str:
    """Return the directory from ``env_var`` if set, otherwise ``default``."""
    override = os.environ.get(env_var)
    return os.path.abspath(override) if override else default


def secrets_dir() -> str:
    """Directory holding the git-ignored ``<server>.env`` credential files."""
    return _override(SECRETS_DIR_ENV, SECRETS_DIR)


def servers_dir() -> str:
    """Directory holding the per-server description/card folders."""
    return _override(SERVERS_DIR_ENV, SERVERS_DIR)


def validate_alias(server: str) -> str:
    """Validate a server alias and return it unchanged.

    Raises :class:`ServerEnvError` when the alias is empty or contains
    characters that could be used for path traversal.
    """
    if not _ALIAS_RE.match(server or ""):
        raise ServerEnvError(f"Invalid server alias: {server!r}")
    return server


def env_path(server: str) -> str:
    """Absolute path of the credential file for ``server``."""
    return os.path.join(secrets_dir(), f"{validate_alias(server)}.env")


def server_dir(server: str) -> str:
    """Absolute path of the description/card folder for ``server``."""
    return os.path.join(servers_dir(), validate_alias(server))


def example_path(server: str) -> str:
    """Absolute path of the committed ``env.example`` template for ``server``."""
    return os.path.join(server_dir(server), "env.example")


def list_servers() -> list[str]:
    """Return the sorted aliases of all servers described under ``servers/``."""
    root = servers_dir()
    if not os.path.isdir(root):
        return []
    return sorted(
        name
        for name in os.listdir(root)
        if os.path.isdir(os.path.join(root, name)) and _ALIAS_RE.match(name)
    )


def has_secrets(server: str) -> bool:
    """Whether a credential file exists for ``server``."""
    return os.path.exists(env_path(server))


def servers_with_secrets() -> list[str]:
    """Return aliases of servers that are both described and have credentials."""
    return [server for server in list_servers() if has_secrets(server)]


def load_env(path: str) -> dict[str, str]:
    """Parse a flat ``KEY=VALUE`` file without any external dependency.

    Values may be optionally wrapped in single or double quotes. Empty lines and
    lines starting with ``#`` are ignored. Inline comments are intentionally NOT
    stripped, so a literal ``#`` inside a password survives. Keys are returned
    in file order.
    """
    if not os.path.exists(path):
        raise ServerEnvError(f"Missing environment file: {path}")

    env: dict[str, str] = {}
    with open(path, "r", encoding="utf-8-sig") as fh:
        for raw in fh:
            line = raw.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, _, value = line.partition("=")
            key = key.strip()
            value = value.strip().strip('"').strip("'")
            if key:
                env[key] = value
    return env


def read_value(server: str, key: str) -> str:
    """Return a single credential value for ``server`` (never logged)."""
    return load_env(env_path(server)).get(key, "")


def validate_ssh(env: dict[str, str]) -> None:
    """Ensure every key required for an SSH connection is present.

    Raises :class:`ServerEnvError` listing the missing keys (names only, never
    values).
    """
    missing = [key for key in SSH_REQUIRED_KEYS if not env.get(key)]
    if missing:
        raise ServerEnvError(
            "Missing required SSH key(s): " + ", ".join(missing)
        )


def _atomic_write(path: str, text: str) -> None:
    """Write ``text`` to ``path`` atomically and restrict its permissions.

    The file is written to a temporary sibling first and then moved into place,
    so a crash never leaves a half-written credentials file. On POSIX the final
    file is chmod'ed to ``600``.
    """
    directory = os.path.dirname(path)
    if directory:
        os.makedirs(directory, exist_ok=True)
    tmp = f"{path}.tmp"
    with open(tmp, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(text)
    os.replace(tmp, path)
    try:
        os.chmod(path, 0o600)  # best effort; no effect on Windows
    except OSError:
        pass


def write_env(path: str, values: dict[str, str]) -> None:
    """Write an ordered ``KEY=VALUE`` file (comments are not preserved)."""
    text = "\n".join(f"{key}={value}" for key, value in values.items())
    _atomic_write(path, text + "\n")


def set_key(server: str, key: str, value: str) -> str:
    """Set ``key`` to ``value`` in ``server``'s file, preserving other lines.

    Existing comments and line order are kept; the key is updated in place or
    appended when it does not exist yet. Returns the file path. The value is
    written to disk only and is never printed.
    """
    path = env_path(server)
    lines: list[str] = []
    found = False
    if os.path.exists(path):
        with open(path, "r", encoding="utf-8-sig") as fh:
            for raw in fh:
                line = raw.rstrip("\n")
                stripped = line.strip()
                if not stripped or stripped.startswith("#") or "=" not in line:
                    lines.append(line)
                    continue
                existing_key, _, _ = line.partition("=")
                if existing_key.strip() == key:
                    lines.append(f"{key}={value}")
                    found = True
                else:
                    lines.append(line)
    if not found:
        lines.append(f"{key}={value}")
    _atomic_write(path, "\n".join(lines) + "\n")
    return path


def init_from_example(server: str, overwrite: bool = False) -> str:
    """Create ``secrets/<server>.env`` from the committed ``env.example``.

    Refuses to overwrite an existing credentials file unless ``overwrite`` is
    ``True``. Returns the path of the created file.
    """
    destination = env_path(server)
    if os.path.exists(destination) and not overwrite:
        raise ServerEnvError(f"Refusing to overwrite existing file: {destination}")
    source = example_path(server)
    if not os.path.exists(source):
        raise ServerEnvError(f"Missing example file: {source}")
    with open(source, "r", encoding="utf-8-sig") as fh:
        text = fh.read()
    _atomic_write(destination, text)
    return destination
