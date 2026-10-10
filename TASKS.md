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
- Секреты вынесены в git-ignored `secrets/` (значения в чат не выводятся).
- Перенесены `metapromt-smartape-1` (prod), `metapromt-vm-ru-1` (old_prod),
  `metapromt-monitor`.
- Глобальный реестр `servers.yaml`: префиксные ключи + `aliases` + `infra_repo`.
- Глобальные навыки заменены тонкими stub-ами со ссылкой сюда.
- `D:\DEV\platform\docs\infra\*` перенесён сюда (сначала во временную папку).

**Осталось (отдельная работа):**

1. **Раскидать перенесённые доки** из `_incoming_platform_docs/` по серверам:
   - `ruvds_de_security_audit.md`, `lightlm_devops_guide.md`,
     `litellm_*_migration_guide.md` → `servers/metapromt-ruvds-de/docs/`
     (или `metapromt-old-prod` — уточнить принадлежность по содержимому).
   - `metapromt_vm_ru_1/*` → `servers/metapromt-old-prod/docs/`.
   - `prod_test_vm/*` → `servers/metapromt-prod-test/docs/` (карточку создать).
   - `dev_local/*`, `local_dev_compose/*` → обобществлённые локальные доки
     (обезличенные) — решить: сюда в `docs/` или оставить в platform.
   - `platform_infra_briefing_ru.md/.docx` → распределить/обезличить.
   - После раскладки — удалить временную папку `_incoming_platform_docs/`.
2. **Завести карточки** для `metapromt-prod-test`, `metapromt-old-prod` при
   необходимости; перенести `servers/metapromt-smartape-1/docs/*` ссылки.
3. **Проверить/обновить ссылки** в platform-репозитории, которые указывали на
   `docs/infra/...` (правила `.cursor/rules`, `AGENTS.md`, скрипты) — они должны
   ссылаться на этот репозиторий или на обезличенные доки.
4. **LiteLLM как компонент:** решить, выносить ли `metapromt-litellm-*` на
   уровень `skills/` (если LiteLLM появится на нескольких серверах).
5. **PNG/секрет-артефакты:** проверить, что среди перенесённых доков нет
   реальных секретов (`.env` перенесены как git-ignored; проверить прочее).
6. Проработать правило именования серверов на уровне глобального `AGENTS.md`.

---

## T-002 — (шаблон для новых задач)

**Статус:** todo.
**Описание:** …
**Что сделать:** …
