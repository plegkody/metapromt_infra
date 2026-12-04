# Project Rules — metapromt_infra

This repository manages **many remote servers**. Everything specific to one
server lives under `servers/<alias>/`; credentials are kept out of version
control under `secrets/`.

## Repository Structure (Mandatory)

- `servers/<alias>/` — everything belonging to one server: `server.md` (card),
  `env.example` (key template), `docs/`, `scripts/`, `skills/`.
- `skills/<name>/` — company-wide skills that span several servers (e.g. monitoring).
- `secrets/<alias>.env` — git-ignored credentials for that server (never commit).
- `common/` — shared helpers (e.g. `common/env.py`).
- `tools/` — CLI entry points (`tools/ssh.py`, `tools/env.py`).
- `tests/` — unit tests; run `python -m unittest discover -s tests -t .`.

The server alias is the join key: it names both `servers/<alias>/` and
`secrets/<alias>.env`.

## Scope — This Repo Is the MetaPromt Infrastructure SSOT (Mandatory)

This repository is the **single source of truth for the infrastructure of the
MetaPromt direction** — server cards, per-server skills, connection parameters
and infrastructure documentation. The global `servers.yaml` registry
(`~/.config/opencode/servers.yaml`) keeps concrete addresses and the
`infra_repos` map; each server entry names its owning repo with
`infra_repo: metapromt`, which resolves to this repository. Skills and docs refer
to a server by its logical key.

Servers belonging to **other directions** (e.g. PLEGKODY / personal servers) MUST
NOT be added here; they belong to their own infrastructure repository —
PLEGKODY lives in **`D:\DEV\plegkody_infra`** (`infra_repos.plegkody`), and more
direction repos may appear in future. Ownership follows the server's alias prefix,
not the data it hosts: a `plegkody-*` server stays in `plegkody_infra` even while
it temporarily holds MetaPromt data (e.g. `plegkody-ru-yandex-vm-1`).

## Naming Convention (Mandatory)

- Every server alias, server card, `env.example`, skill and main resource that
  belongs to an organization MUST be prefixed with the organization name:
  `metapromt-` for MetaPromt, `plegkody-` for personal/PLEGKODY resources
  (e.g. `metapromt-ruvds-de`, `metapromt-smartape-1`, `metapromt-prod`).
- The prefix makes the owning direction explicit and prevents mixing
  organizations. The global registry keeps human-friendly `aliases`
  (e.g. `ruvds-de`, `smartape-1`, `prod`) that resolve to the prefixed key.

## Skills Placement (Mandatory)

- **Generic, organization-neutral skill** (applies to any server/direction, e.g.
  monitoring) → keep it **global** (`~/.agents/skills/<name>/`), parameterized via
  the registry — never hardcode a server. Example: `server-monitor`.
- **Company-wide skill** (spans several servers of the organization) → `skills/<name>/`.
- **Server-specific skill** (applies to exactly one server) →
  `servers/<alias>/skills/<name>/`.
- These project skill directories are loaded directly via `skills.paths` in
  `~/.config/opencode/opencode.jsonc`; when you add a new `servers/<alias>/skills/`
  directory, add its path there too. No redirect stubs are needed.
- Skills that belong to **other directions** (PLEGKODY) are not kept here.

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

## SSH Access — Use the Persistent Channel (Mandatory)

All SSH work on a managed server goes through the **global `ssh-channel`
skill** (one persistent tunnel per server, driven by the `channel:` block in the
global registry `~/.config/opencode/servers.yaml`). This is what prevents the
server-side connection-storm blocks (UFW `limit`, fail2ban, `MaxStartups`) that
repeatedly broke access (tasks #112/#113). The channel publishes the server under
its logical registry key (e.g. `metapromt-prod`) — use that name, not a
per-command direct alias:

```powershell
python "C:\Users\plegk\.config\opencode\skill\ssh-channel\channel.py" ensure metapromt-prod
ssh metapromt-prod "<command>"
```

When provisioning a new server, add a `channel:` block (`ssh_port`, `user`,
`key`, `forwards`) to its entry in `servers.yaml`, then `channel.py ensure <key>`
and (once, elevated) `channel.py install-hosts`. The direct alias stays the
fallback of last resort. Full details live in the global `ssh-channel` skill and
the global AGENTS.md "Remote Server Access" rule.

## Adding a New Server (Mandatory)

1. Create `servers/<alias>/server.md` and `servers/<alias>/env.example`.
2. Create the git-ignored credentials: `python tools/env.py init <alias>` and
   set the required keys via `python tools/env.py set` (values on stdin).
3. Verify access with `python tools/ssh.py <alias> --check` and a harmless
   command.
4. Record the onboarding in that server card's change log.

## Task Tracking (Mandatory)

Task policy is **global** — see `~/.config/opencode/AGENTS.md` → "Task Lifecycle" and
"Task Routing — Data-Driven Local Configurator". This repository carries no task rules
of its own, only the parameters below.

- **Repository key:** `metapromt-infra` (in `~/.config/opencode/task-routing.yaml`).
- **Resolved default:** organization 1 (MetaPromt), top level (no project configured yet).
  When infra work belongs to a specific product project, record it in
  `task-routing.yaml` — never decide the org/project ad hoc in chat.
- **Resolve before any task operation** (never guess an organization):
  ```powershell
  python "C:\Users\plegk\.config\opencode\skill\task-routing\task_routing.py" resolve `
    --repo "D:\DEV\metapromt_infra" [--text "<task summary>"] [--path "<changed file>"]
  ```
- **Commits:** behaviour-changing commits carry `[#<task_id>]` and a
  `Task #<task_id>: <title>` line; documentation-only commits carry no task number.

## Documentation Commits (Mandatory)

- **Every document change MUST be committed.** Any created or modified document
  in this repository - `servers/<alias>/docs/**`, `server.md`, `skills/**`,
  `AGENTS.md`, scripts and any other Markdown/doc - must be committed in the
  same session. Never leave document changes as uncommitted working-tree changes.
- Documentation-only commits are expected and normal (there is nothing to test);
  create them without waiting to be asked, and report the commit hash to the
  operator.
