# Project Rules — metapromt_infra

This repository manages **many remote servers**. Everything specific to one
server lives under `servers/<alias>/`; credentials are kept out of version
control under `secrets/`.

## Repository Structure (Mandatory)

- `servers/<alias>/` — everything belonging to one server: `server.md` (card),
  `env.example` (key template), `docs/`, `scripts/`.
- `secrets/<alias>.env` — git-ignored credentials for that server (never commit).
- `common/` — shared helpers (e.g. `common/env.py`).
- `tools/` — CLI entry points (`tools/ssh.py`, `tools/env.py`).
- `tests/` — unit tests; run `python -m unittest discover -s tests -t .`.

The server alias is the join key: it names both `servers/<alias>/` and
`secrets/<alias>.env`.

## Secrets & Environment Files (Mandatory)

- **NEVER expose the contents of any credentials file to the agent chat or tool
  output.** This includes `Read`/`Get-Content`/`cat` of `secrets/*.env` (or any
  `.env`), and echoing secret values.
- Consume env values **only** through the scripts: `common/env.py` (`load_env`,
  `read_value`) and the CLIs `tools/ssh.py` / `tools/env.py`. Raw values must
  never enter the agent's context.
- The same applies to credentials stored on servers (e.g. `/srv/.../.env`):
  consume them via a remote command/script and pipe directly into the target
  operation; never `cat` them into the chat.
- Public SSH keys (`authorized_keys`) are **not** secrets and may be handled
  normally.
- Credentials live per server in `secrets/<alias>.env` (git-ignored). To
  create/update them safely use `python tools/env.py` (values are read from
  stdin, never from the command line, so they do not reach shell history).

## Server Cards (Mandatory)

- The single source of truth for each server is its card at
  `servers/<alias>/server.md`. Read it BEFORE any operation on that server.
- After **every** change on the server (software, config, users, files,
  deployments), append an entry to the «Журнал изменений» section of that
  server's card: timestamp (MSK), who did it, under which user, and what exactly
  changed (including command results or details useful to the next agent). Keep
  the description sections of the card up to date as facts evolve.

## Adding a New Server (Mandatory)

1. Create `servers/<alias>/server.md` and `servers/<alias>/env.example`.
2. Create the git-ignored credentials: `python tools/env.py init <alias>` and
   set the required keys via `python tools/env.py set` (values on stdin).
3. Verify access with `python tools/ssh.py <alias> --check` and a harmless
   command.
4. Record the onboarding in that server card's change log.
