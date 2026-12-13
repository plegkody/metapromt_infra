---
name: metapromt-vm-ru-1
description: LEGACY — former MetaPromt production server (logical key `metapromt-old-prod`, the `.com` VM, 84.252.143.236), now the test server and currently unreachable after a hosting incident. Kept for historical reference only. The current production server is managed by the `metapromt-smartape-1` skill (key `metapromt-prod`). Use only when explicitly investigating the old server or the domain migration. Authoritative content lives in the metapromt_infra repo (D:\DEV\metapromt_infra\servers\_archive\metapromt-vm-ru-1\).
compatibility: opencode
---

# metapromt-vm-ru-1 — LEGACY former production server (`metapromt-old-prod`)

> **Canonical location (archive):** `D:\DEV\metapromt_infra\servers\_archive\metapromt-vm-ru-1\`.
> **Not loaded automatically:** the archive path is intentionally absent from `skills.paths` in
> `~/.config/opencode/opencode.jsonc`. This is a historical document — open it directly read-only.
>
> **This server is no longer production.** The former production VM (the `.com` host, logical key
> `metapromt-old-prod`) is now the test server and is currently unreachable after a hosting incident.
>
> All active deployment and operations target the **current production server**:
> - logical key **`metapromt-prod`** in the global registry `C:\Users\plegk\.config\opencode\servers.yaml`;
> - managed by the **`metapromt-smartape-1`** skill;
> - access: `ssh {{metapromt-prod.ssh_alias}}`.
>
> Addresses for the old server live in `servers.yaml` under the `metapromt-old-prod` key. Never hardcode them.

## When to use

- Only when the operator explicitly asks about the **old** server, its data, or the old-domain → new-domain
  migration. For all normal production work, use `metapromt-smartape-1` (key `metapromt-prod`).

## Service map (old server, for reference)

- **Portal / API**: old vhost → `127.0.0.1:8000` (FastAPI, systemd); schema `metapromt`; DB container `metapromt-age`.
- **Langfuse**: self-hosted, `127.0.0.1:3000`.
- **WordPress tenants** `*.test-blog.<old domain>` were hosted here — they stay on the old server and were not migrated.

## Migration reference

- Core-function migration to the current production server: `D:\DEV\metapromt_infra\servers\_archive\metapromt-vm-ru-1\docs\domain_migration_metapromt_ru.md` (moved from the Platform repo).
- New-server onboarding, runbook and change log: `D:\DEV\metapromt_infra\servers\metapromt-smartape-1\`.
