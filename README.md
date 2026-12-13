# metapromt_infra

Infrastructure repository for managing remote servers (provisioning, SSH access,
server documentation and operational scripts). It is designed to hold **many
servers in one place**, with a clear separation between:

* **committed, shareable content** — server cards, docs and scripts;
* **secret credentials** — per-server `.env` files that are **never** committed.

## Directory layout

```
metapromt_infra/
├── AGENTS.md                  # project rules for the agent
├── README.md                  # this file
├── requirements.txt           # python dependencies (paramiko)
├── .gitignore                 # ignores secrets/ and *.env
│
├── common/                    # shared, reusable python helpers
│   └── env.py                 # locate/read/write per-server credentials
├── tools/                     # command-line entry points
│   ├── ssh.py                 # run commands on a server over SSH
│   └── env.py                 # inspect / create / update credentials
│
├── servers/                   # one folder per server (committed)
│   ├── metapromt-<alias>/     # organization-prefixed alias (metapromt-, plegkody-)
│   │   ├── server.md          # server card — single source of truth
│   │   ├── env.example        # template listing the required env keys
│   │   ├── docs/              # access instructions, runbooks
│   │   ├── scripts/           # server-side scripts kept in source control
│   │   └── skills/            # skills that apply to THIS server only
│   └── _archive/              # decommissioned servers (history only, see _archive/README.md)
│
├── skills/                    # company-wide skills (span several servers)
│
├── secrets/                   # GIT-IGNORED credentials (not committed)
│   └── metapromt-<alias>.env  # real values for that server
│
└── tests/                     # unit tests for common/ and tools/
```

### Naming & skills (see `AGENTS.md`)

* Every server alias and resource is prefixed with the owning organization:
  `metapromt-` (MetaPromt) or `plegkody-` (personal/PLEGKODY). This repo holds
  only **MetaPromt** infrastructure.
* Company-wide skills live in `skills/`; single-server skills live in
  `servers/<alias>/skills/`; generic, organization-neutral skills stay global
  (`~/.agents/skills/`). These project dirs are loaded via `skills.paths` in
  `~/.config/opencode/opencode.jsonc` (no redirect stubs).
* Decommissioned servers are moved to `servers/_archive/<alias>/` with their card,
  docs and skills; archive skill paths are **not** registered in `skills.paths`.
  See `servers/_archive/README.md`.

### Why this split

* Every server gets its own subtree (`servers/<server>/`) holding **everything
  that belongs to that server** — its card, its docs and its scripts.
* Credentials live in a **separate, git-ignored directory** (`secrets/`) rather
  than inside the server folder, so they can never be committed by mistake and
  a single `.gitignore` rule (`secrets/`, `*.env`) protects all servers.
* The server alias (`trendkey`) is the join key: it names both
  `servers/<alias>/` and `secrets/<alias>.env`.

## Secrets — do's and don'ts

* **Never** commit a `secrets/*.env` file and **never** print its values into a
  terminal, a log or the agent's context.
* Read credentials only through the helpers (`common/env.py`) or the CLI
  (`tools/env.py`), which print key names but never values.
* Templates (`servers/<server>/env.example`) are safe to commit and contain only
  placeholders.

### Environment schema (per server)

| Key | Required | Purpose |
|---|---|---|
| `SSH_HOST` | yes | hostname or IP of the server |
| `SSH_PORT` | no (default `22`) | SSH port |
| `SSH_USER` | yes | SSH user |
| `SSH_PASSWORD` | yes | SSH password |
| `SSH_TIMEOUT` | no (default `15`) | connection timeout, seconds |
| `ISP_URL` / `ISP_LOGIN` / `ISP_PASSWORD` | no | ISPmanager panel creds (used by `trendkey`) |
| `VM_URL` / `VM_LOGIN` / `VM_PASSWORD` | no | SmartApe VMmanager panel creds (used by `smartape-1`) |

Panel credentials are **provider-specific**; the tools only require the `SSH_*`
keys and ignore any others.


## Common workflows

Run all commands from the repository root.

```powershell
# List servers and whether their credentials are present
python tools/ssh.py --list

# Run a command on a server (quote it if it contains spaces)
python tools/ssh.py trendkey "uptime"
python tools/ssh.py trendkey -c "df -h"

# Open an interactive shell
python tools/ssh.py trendkey --shell

# Verify which credential keys are present (values hidden)
python tools/ssh.py trendkey --check

# Credential management
python tools/env.py init trendkey                     # copy env.example -> secrets/
echo "VALUE" | python tools/env.py set trendkey SSH_PASSWORD
python tools/env.py show trendkey                     # key names only
python tools/env.py check trendkey                    # validate required keys

# Run the test suite
python -m unittest discover -s tests -t .
```

## Adding a new server

1. Create the folder and card: `servers/<alias>/server.md` (copy the structure of
   an existing card).
2. Add `servers/<alias>/env.example` with the required keys.
3. Create the git-ignored credentials file and fill it in:
   `python tools/env.py init <alias>` then
   `echo "<value>" | python tools/env.py set <alias> SSH_PASSWORD`.
4. Verify: `python tools/ssh.py <alias> --check` and
   `python tools/ssh.py <alias> "whoami; hostname"`.

## Rules

See `AGENTS.md` for the mandatory rules (secret handling, server cards and the
change-log discipline).

## Credentials (secrets) — что НЕ попадает в репозиторий и как их восстановить

Каталог `secrets/` и любые файлы `*.env` **исключены из git** (`.gitignore`). Поэтому при копировании/клонировании этого репозитория **пароли, токены и ключи НЕ переносятся** — их нужно восстановить отдельно.

### Какие секретные файлы существуют (только имена)

| Файл (`secrets/`) | Назначение |
|---|---|
| `metapromt-smartape-1.env` | SSH и панель VMmanager прод-сервера (smartape-1) |
| `metapromt-smartape-1.prod.be.env` | backend `be/.env` продуктивного контура (БД, JWT, Langfuse, LiteLLM, ключи шифрования) |
| `metapromt-smartape-1.test.be.env` | backend `be/.env.test` тестового контура |
| `trendkey.env` | SSH и ISPmanager сервера trendkey |
| `kezhelis_litellm_keys.md` | ключи LiteLLM (справочный документ) |

> У `metapromt-ruvds-de` есть `env.example`, но реальный `secrets/metapromt-ruvds-de.env` в этом наборе отсутствует — при необходимости получить у администратора.

### Как восстановить секреты

1. Получить файлы по защищённому каналу у администратора (Павел) — **не** через git, чат или публичные ссылки.
2. Положить их в `secrets/` с теми же именами (см. таблицу). Каталог уже в `.gitignore`.
3. Проверить наличие (значения не показываются):
   `python tools/env.py list`
   `python tools/env.py check metapromt-smartape-1`
4. SSH-env можно создать из шаблона: `python tools/env.py init <server>`, затем заполнить секреты:
   `echo "<value>" | python tools/env.py set <server> SSH_PASSWORD`.
5. **Никогда** не коммитить `secrets/` и `*.env` и не печатать их значения.

### Шаблоны переменных (env.example)

В репозитории лежат **шаблоны**: не-секретные значения уже проставлены, секреты заменены на `CHANGE_ME`.

- `servers/<server>/env.example` — SSH/панель по каждому серверу;
- `servers/metapromt-smartape-1/backend.prod.env.example` — backend prod (`be/.env`);
- `servers/metapromt-smartape-1/backend.test.env.example` — backend test (`be/.env.test`);
- `servers/*/skills/*/.env.example` — env отдельных навыков.

В backend-шаблонах нужно заполнить (значения взять из `secrets/*.be.env` или у администратора):

| Переменная | Что это | Откуда взять |
|---|---|---|
| `POSTGRES_CONNECTION_STRING` | строка подключения к БД | `secrets/metapromt-smartape-1.{prod,test}.be.env` |
| `AUTH_JWT_SECRET` | секрет подписи JWT | там же |
| `DEFAULT_SUPERADMIN_PASSWORD` | пароль стартового супер-админа | там же |
| `LITELLM_VIRTUAL_KEY` | виртуальный ключ LiteLLM | там же / у администратора LiteLLM |
| `LANGFUSE_PUBLIC_KEY`, `LANGFUSE_SECRET_KEY` | ключи проекта Langfuse | там же / в UI Langfuse |
| `DATA_ENCRYPTION_KEYS`, `DATA_BLIND_INDEX_KEY` | ключи шифрования / слепого индекса | там же |

Остальные значения в backend-шаблонах уже заполнены и рабочие (URL, порты, имена схем/графов, модели, флаги).

