# Задачи — metapromt_infra

Локальный реестр задач по этому репозиторию (SSOT инфраструктуры MetaPromt).
Формат: статус, краткое описание, что предстоит сделать.

---

## T-001 — Перенос инфраструктуры MetaPromt в этот репозиторий

**Статус:** in progress.

**Цель.** Сделать `metapromt_infra` единственным источником правды по
инфраструктуре серверов направления MetaPromt: описания серверов, инфра-навыки,
документация, параметры подключения. В глобальных навыках оставить только тонкие
«отсылки»/реестр, сами навыки и их актуализация — здесь.

**Сделано:**

- Введено правило именования `metapromt-`/`plegkody-` (глобальный и проектный
  `AGENTS.md`); структура навыков (`skills/` — компания, `servers/<alias>/skills/`
  — один сервер).
- Сервер `ruvds-de` → `servers/metapromt-ruvds-de/` (карточка, навык, скрипты).
- Навыки LiteLLM `litellm-restart` / `litellm-spend` →
  `metapromt-litellm-restart` / `metapromt-litellm-spend` внутри
  `servers/metapromt-ruvds-de/skills/`.
- Секреты вынесены в git-ignored `secrets/` (значения в чат не выводятся);
  из текста навыка ruvds-de убраны (master key, пароль БД, connection string).
- Глобальные навыки `metapromt-smartape-1`, `metapromt-vm-ru-1`,
  `metapromt-monitor` перенесены в репозиторий; в глобальных корнях оставлены
  тонкие stub-отсылки. `ruvds-ru-my` (личный) не тронут.
- Папка `servers/smartape-1` → `servers/metapromt-smartape-1` (+ ссылки);
  `secrets/smartape-1.env` → `secrets/metapromt-smartape-1.env`.
- Глобальный реестр `servers.yaml`: ключи `metapromt-prod`, `metapromt-smartape-1-test`,
  `metapromt-old-prod`, `metapromt-ruvds-de`, `plegkody-ruvds-ru-my` + `aliases`
  + поле `infra_repo`. Обновлены `GLOSSARY.md`, глобальный `AGENTS.md`,
  `deploy-ready-sessions`.
- `D:\DEV\platform\docs\infra\*` перенесён сюда (проверено побайтно: 41 файл),
  из platform удалён и закоммичен (`9ea1c0f0`, 34 файла); импорт лежит во
  временной папке `_incoming_platform_docs/`.
- Коммит репозитория: `6edc13c` (68 файлов). Тесты `python -m unittest` — 42 OK.
- Доки разложены: `servers/metapromt-ruvds-de/docs/`,
  `servers/_archive/metapromt-vm-ru-1/docs/`, `servers/metapromt-smartape-1-test/docs/`, общий
  `docs/` (briefing). Обезличенные локальные доки (`dev_local`,
  `local_dev_compose`) **оставлены в platform** (generic, не привязаны к
  организации/серверу); временная папка `_incoming_platform_docs/` удалена.
- Навыки грузятся напрямую через `skills.paths` (redirect-stub-ы удалены);
  `metapromt-monitor` переделан в **глобальный** компани-агностичный
  `server-monitor`.
- Ссылки в platform на серверные доки поправлены
  (→ `metapromt_infra: servers/<alias>/docs/...`), ключи `{{prod.*}}` →
  `{{metapromt-prod.*}}`; закоммичено (`423b56bf`, 19 файлов).

**Осталось (отдельная работа):**

1. ~~Внутренние ссылки внутри перенесённых доков~~ — сделано: `docs/infra/...`
   заменены на `metapromt_infra: servers/<alias>/docs/...` (и `platform repo:
   docs/infra/dev_local/...` для обезличенных).
2. **Секреты в перенесённых файлах:** проверено — ни один `*.env`/секрет не в
   трекинге; `server_files/**/.env` (git-ignored) остаётся как есть.
3. **`metapromt-smartape-1-test`:** заполнить `secrets/metapromt-smartape-1-test.env` при
   необходимости.
4. **LiteLLM как компонент:** при появлении на нескольких серверах — вынести
   `metapromt-litellm-*` на уровень `skills/`.

---

## T-002 — (шаблон для новых задач)

**Статус:** todo.
**Описание:** …
**Что сделать:** …
