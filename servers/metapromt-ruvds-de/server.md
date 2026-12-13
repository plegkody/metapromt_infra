# Карточка сервера — metapromt-ruvds-de (RUVDS Germany, LiteLLM)

> Единый источник правды об этом сервере. **Перед любой операцией на сервере читай этот файл.**
> После любого изменения на сервере — дополняй секцию «Журнал изменений» (дата/время MSK, кто
> сделал, под каким пользователем, что именно изменилось и что показали команды).
>
> Реквизиты доступа: `secrets/metapromt-ruvds-de.env` (git-ignored). Не выводить значения в чат.
> Подключение: `ssh ruvds-de` (интерактивно) / `ssh -A -o RemoteCommand=none ruvds-de "..."`.
> Реестр: ключ `metapromt-ruvds-de` в `~/.config/opencode/servers.yaml` (алиасы `ruvds-de`,
> `metapromt.ruvds-de`). Навык сервера: `servers/metapromt-ruvds-de/skills/metapromt-ruvds-de/`.

## 1. Общая информация

| Параметр | Значение |
|---|---|
| Алиас в репозитории | `metapromt-ruvds-de` |
| Registry key | `metapromt-ruvds-de` (aliases: `ruvds-de`, `metapromt.ruvds-de`) |
| Название / hostname | RUVDS Germany, `ruvds-f1bet` |
| IP | 195.133.94.48 |
| Провайдер | RUVDS (Германия) |
| ОС | Ubuntu (systemd) |
| Пользователь | `root` (ключ `~/.ssh/plegkody`) |
| Роль | Вспомогательный сервер MetaPromt: LiteLLM (LLM-прокси), Redis, n8n, Telegram Proxy gateway |
| Рабочая директория | `/srv` |

## 2. Доступ

| Способ | Реквизиты |
|---|---|
| SSH (интерактивно) | `ssh ruvds-de` (в конфиге задан `RemoteCommand cd /srv && bash`, `RequestTTY yes`) |
| SSH (одна команда) | `ssh -A -o RemoteCommand=none ruvds-de "..."` |
| Ключ | `~/.ssh/plegkody`, alias `ruvds-de` в `~/.ssh/config` |
| Секреты | `secrets/metapromt-ruvds-de.env` (SSH, LiteLLM master key, БД) |

## 3. Программное обеспечение и сервисы

| Компонент | Детали |
|---|---|
| LiteLLM | Docker-контейнер `litellm-litellm-1` (`ghcr.io/berriai/litellm:rollback-local`), `network_mode: host`, порт `4000` (закрыт UFW; наружу через Nginx `llm.codoproject.ru:443` или SSH-туннель) |
| Redis | `litellm-redis-1` (`redis:7-alpine`), `127.0.0.1:6379` |
| n8n | `n8n` (`n8nio/n8n:latest`), `127.0.0.1:5678` |
| PostgreSQL | `postgresql@14-main`, порт `5432` (БД `litellm_db`, пользователь `plegkody`) |
| Nginx | `0.0.0.0:80,443` (TLS для `llm.codoproject.ru`, `codoproject.ru`) |
| Telegram Proxy | gateway (systemd), см. навык сервера |
| OpenCode | v1.17.8 (`/usr/local/bin/opencode` → `/root/.opencode/bin/opencode`) |
| Панель | ISPmanager (`/usr/local/mgr5`) |
| Docker compose | `/srv/litellm/docker-compose.yml` (litellm + redis) |

Важно (см. навык и `docs/`):
- **Один файрвол — UFW.** Boot-hook ISPmanager `/etc/network/if-up.d/ispmgrfw` отключён
  (`chmod -x`): иначе `iptables-restore` затирает правила UFW при ребуте.
- Порт `4000`/`5432` наружу закрыты; `5432` разрешён только для `45.132.17.216` и docker-подсетей.
- `--detailed_debug` держать выключенным (иначе json-лог растёт и забивает диск).
- Контейнер `litellm-litellm-1` всегда `unhealthy` (в образе нет `curl`) — это норма.
- **fail2ban банит IP за 401 на LiteLLM** (джейлы `nginx-liteLLM-401` / `nginx-liteLLM-admin`,
  файл `/etc/fail2ban/jail.d/litellm.conf`). Доверенные IP, ходящие в LiteLLM, **обязаны** быть
  в `ignoreip` (иначе неверный ключ = 401 = бан всего сервера на 7 дней): продукты/тест
  `91.219.151.244` + `94.198.52.193`, plegkody `45.132.17.216`. Процедура и разбор инцидента —
  `docs/fail2ban_litellm_whitelist.md`.

## 4. Документация

- Аудит безопасности ruvds-de: `docs/ruvds_de_security_audit.md`.
- Fail2ban / whitelist LiteLLM (`ignoreip`, unban, инцидент 11.10.2026): `docs/fail2ban_litellm_whitelist.md`.
- LiteLLM/Platform DevOps: `docs/lightlm_devops_guide.md` (уточнить принадлежность при раскладке).
- Группы моделей LiteLLM v2 (состав, добавление без рестарта, уроки vision): `docs/litellm_model_groups.md`.
- Миграции LiteLLM: `docs/litellm_*_migration_guide.md`.
- Навык сервера (операции, диагностика, уроки): `skills/metapromt-ruvds-de/SKILL.md`.

## 5. Ограничения / риски

- LiteLLM обслуживает Platform (переменная `LITELLM_BASE_URL` в `be/.env` → `https://llm.codoproject.ru/v1`).
- Локальная разработка (Win11) не достучится до LiteLLM по 443 напрямую — нужен SSH-туннель
  (`ruvdsde:4000`), см. навык.
- PostgreSQL падал 16.08.2026 из-за переполнения диска логом LiteLLM (81 G) — держать ротацию логов.

## 6. Журнал изменений

| Дата/время (MSK) | Кто | Пользователь | Что изменилось |
|---|---|---|---|
| 10.10.2026 ~21:00 | агент | локально (репо) | Сервер заведён в метапромт-инфраструктуру: создана карточка `servers/metapromt-ruvds-de/server.md`, `env.example`; навык перенесён из глобального `ruvds-de` → `servers/metapromt-ruvds-de/skills/metapromt-ruvds-de/` (переименован в `metapromt-ruvds-de`); скрипты `health_check.py`, `tg_add_bot.py` перенесены. Секреты (LiteLLM master key, пароль БД) вынесены в git-ignored `secrets/metapromt-ruvds-de.env`, из текста навыка удалены. Навыки LiteLLM перенесены как `metapromt-litellm-restart` / `metapromt-litellm-spend`. В глобальном корне оставлены stub-ы-отсылки. |
| 11.10.2026 ~11:30 | агент | root (read-only) | **Диагностика: 500 embeddings — это НЕ исчерпание файловых дескрипторов.** Собран срез: `fs.file-max` ≈ 9.2e18, `fs.nr_open` 1048576, `/proc/sys/fs/file-nr` allocated = **3552**; у процесса `litellm-litellm-1` открыто **~40 fd** (30 socket) при лимите **1048576/1048576**; `EMFILE`/`Too many open files` в логах — **0**; `ESTABLISHED` к `:443` — 2, `CLOSE_WAIT`/`TIME_WAIT` к `:443` — 0/0; Redis без `rejected`/`evicted`. Вывод: дескрипторы далеко не исчерпаны; 500 на `text-embedding-3-large` (`openai.APIConnectionError: Connection error`) — залипшее httpx-соединение старого образа `rollback-local` (канонический урок в навыке). Контейнер был рестартнут в 08:06 UTC (RestartCount=0) — после рестарта embeddings отдают `200`. **Изменений на сервере не вносилось** (только read-only + удалены временные `/tmp/diag*.sh`). |
| 11.10.2026 ~21:45 | агент | root (правка конфига) | **Whitelist fail2ban для LiteLLM (новый сервер).** Продуктивный сервер (SmartApe, `91.219.151.244` + вторичный `94.198.52.193`) не был в `ignoreip` после переезда → запросы к LiteLLM с невалидным ключом (401) загнали IP хоста в бан на 7 дней (джейл `nginx-liteLLM-admin`); прод и тест-контур (один хост) потеряли доступ к `llm.codoproject.ru:443` — агенты не отвечали. Снят бан (`fail2ban-client set nginx-liteLLM-admin unbanip 91.219.151.244`), в оба джейла в `ignoreip` добавлены `91.219.151.244 94.198.52.193`, выполнен `fail2ban-client reload`. Проверено: с сервера `:443` — OPEN, `GET /v1/models` с прод-ключом → `200`. Бэкап конфига: `/etc/fail2ban/jail.d/litellm.conf.bak-<ts>`. Документ: `docs/fail2ban_litellm_whitelist.md`. |
| 20.11.2026 ~13:50 | агент | root (LiteLLM Admin API) | **Новая организация Kezhelis: созданы две команды LiteLLM и виртуальные ключи к ним** — `kezhelis_main` и `kezhelis_smarthim` (модели `*`, лимиты TPM/RPM и бюджет не заданы, срок — бессрочно), каждая со своим ключом (`key_alias` = имя команды, ключ привязан к команде, без user_id). Проверено: `GET /v1/models` с каждым ключом → `200`. Team ID: `kezhelis_main` = `1a954d2c-a20e-40ba-95c5-65c97a840e49`, `kezhelis_smarthim` = `c989447a-b94e-499f-b78d-9319b1a20b28`. Значения ключей записаны только в git-ignored `secrets/kezhelis_litellm_keys.md` (в репозиторий не попадают); временные файлы на сервере удалены. |
| 10.12.2026 ~14:15 MSK | агент | root (LiteLLM Admin API) | **Добавлена vision-группа `deepseek-v4-flash-vision` (задача #1776).** Причина: распознавание изображений на Platform молча уходило в текстовую модель (OpenRouter 401 + failover), фото кабеля «распознавалось» как гитара. Нативный провайдер `deepseek` вырезает `image_url`, поэтому создан OpenAI-совместимый passthrough (`openai/deepseek-flash` @ `https://api.deepseek.com`, credential `deepseek_metapromt_1`, `supports_vision:true`). Через `POST /model/new` (127.0.0.1:4001), **аддитивно, без рестарта**. Проверено тестовой картинкой: `deepseek-v4-flash-vision` → «A blue triangle…». Детали и правила: `docs/litellm_model_groups.md`. |
