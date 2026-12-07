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

| 07.12.2026 ~10:30 | агент | root (security) | **Ротация SSH-ключа оператора; админ-API v1 закрыт снаружи; LiteLLM v2 установлен.** Новый ключ `plegkody_20261204`; старые `pORa…`/`EwVc…` удалены. Nginx: `/credentials`, `/model*`, `/key*`, `/user*`, `/team*`, `/config*`, `/spend*`, `/version` и `/v1/<то же>` — только 127.0.0.1; снаружи 403, `/v1/*` доступен. v2: `/srv/litellm2`, `127.0.0.1:4001`, DB `litellm_v2`, Docker Secrets; мигрированы users/teams/keys/models (2/20/88/15), статистика не мигрирована. Детали: `docs/security/2026-12-07-rotations-and-litellm-v2.md`. |

| 07.12.2026 ~10:45 | агент | root (cutover) | **LiteLLM v2 cutover; v1 остановлен; дамп БД снят.** Ключи провайдеров заведены только в v2 (`metapromt_openai`, `deepseek_metapromt_1`, `metapromt_perplexity`); старые credentials удалены из v1. Nginx: `/v1/*` → v2 (4001), админ/info/health/version снаружи 403, локально 200; неизвестные пути 404. v1 `litellm` остановлен (БД сохранена), дамп `litellm_db_v1_20261207.dump` (602431960 B, sha256 `5977d299…`), локально `D:\METAPROMPT\backups`. OpenAI 429 (нет кредитов), DeepSeek/Perplexity 200. `llm2` DNS получен; далее — redirect на llm (см. строку ниже). |

| 07.12.2026 ~10:55 | агент | root (endpoint) | **Новый LiteLLM v2 оставлен на `llm.codoproject.ru`; `llm2.codoproject.ru` — 301 redirect на llm (сертификат выпущен, второй API не используется).** Публично на llm: только `/v1/*`; `/credentials`, `/model/*`, `/health`, `/version` → 403; `/` → 404; локально админ/health → 200. DeepSeek через публичный llm → 200; OpenAI — 429 (нет кредитов). |
| 07.12.2026 ~11:00 | агент | root (security) | **Catch-all default_server для wildcard DNS (неизвестные Host/SNI → 444) и проверка OpenAI.** Добавлен `00-default-deny.conf` (80/443, self-signed cert); известные vhost'ы не затронуты. OpenAI после пополнения: embeddings 200, chat gpt-5.4-nano 200. |
| 07.12.2026 ~11:45 | агент | root (security) | **Whitelist API, аудит и мониторинг.** `/v1` на llm: allow 127.0.0.1/::1 + 91.219.151.244/94.198.52.193, deny all (локально 403, прод с ключом 200). Добавлены auditd-правила на `/etc/litellm2/secrets` и конфиги v2; ежедневный отчёт `/var/log/litellm_api_daily.log`; fail2ban ignoreip для прод-IP. Старые v1-секреты удалены с рабочей машины; старые SSH-ключи на prod/ruvds отсутствуют. |
| 07.12.2026 ~11:55 | агент | root (decision) | **Образ v2 оставлен `rollback-local` по решению оператора; апгрейд не выполняется.** Будущий апгрейд — отдельным окном, с бэкапом/откатом и предварительным согласованием. |
| 07.12.2026 ~12:30 | агент | root (providers) | **Recraft credential и фикс #1745.** Создан `metapromt_recraft`, привязан к recraftv3/recraftv4_1/recraftv4_1_flash_v2; генерация изображения → 200. Повтор шага 25814: run 7419 finished, file 30074, content item 1050 → awaiting_publication. Создана задача #1752 (тело ответа прокси в ошибке шага). |
