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
| Название / hostname | RUVDS Germany; hostname в `/etc/hostname` — `ruvds-f1bet` (выдан провайдером, менять не планируется: затрагивает Exim/ISPmanager/сертификаты). Логическое имя — `metapromt-ruvds-de` |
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
| Игорь (`presentstan`), выдан 26.12.2026 | Non-root SSH `presentstan@195.133.94.48` (ключ `presentstan@gmail.com`, без sudo/docker) + LiteLLM v2 `proxy_admin` (`presentstan@gmail.com`, ключ `presentstan_admin`); учётные данные — `/home/presentstan/ACCESS.txt` (600, presentstan); детали — `docs/access_presentstan.md` |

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

- Доступ Игоря (`presentstan`) — non-root SSH + LiteLLM v2 admin (26.12.2026): `docs/access_presentstan.md`.
- Аудит безопасности ruvds-de: `docs/ruvds_de_security_audit.md`.
- Повторная кража OpenAI-ключа (27.11.2026, вызовы в обход LiteLLM, отзыв доступов): `docs/openai_key_incident_2026-11-27.md`.
- Рабочий план усиления безопасности (чек-лист P0/P1/P2): `docs/openai_key_hardening_plan.md`.
- Первый разбор утечки OpenAI-ключа (23.11.2026, перевод ключей только в БД): `docs/openai_key_incident_2026-11-23.md`.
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
| 27.11.2026 ~04:36 | агент | root (правка доступов) | **Повторная утечка OpenAI-ключа; временно отозваны доступы разработчиков.** Разбор: `docs/openai_key_incident_2026-11-27.md`. Траты 24–26.11 на `gpt-6-astra` ($19.70) и др. идут мимо LiteLLM (в `LiteLLM_SpendLogs` вызовов `gpt-6*` нет) — ключ используют напрямую в api.openai.com. `LITELLM_SALT_KEY` не задан → соль = `LITELLM_MASTER_KEY`. Отозвано: `presentstan@gmail.com` (root-ключ закомментирован, удалён из `.htpasswd_litellm`, роль в LiteLLM → `internal_user`); `dgutman` (ключ `gluush@gmail.com` закомментирован, `NOPASSWD: ALL` отключён, удалён из группы `docker`). Ключ оператора `plegkody@gmail.com` не тронут. Бэкапы: `/root/authorized_keys.bak.20261127_043602`, `/home/dgutman/authorized_keys.bak.20261127_043602`, `/root/dgutman.sudoers.bak.20261127_043602`, `/root/htpasswd_litellm.bak.20261127_043602`. Проверено: активен только ключ `plegkody@gmail.com`; в группе `docker` только `root`; LiteLLM `proxy_admin` только `plegkody@gmail.com`. |
| 27.11.2026 ~05:20 | агент | root (P1) | **P1-меры по плану `docs/openai_key_hardening_plan.md`.** Установлен и включён `auditd` (правила: чтение `.env`/`config.yaml`, `authorized_keys`, `sudoers.d`, `pg_hba.conf`, запуск `psql`/`docker`/`sudo`); `auditd.service` с `ProtectHome=true` не видит `/root`, поэтому правила применяет отдельный юнит `litellm-audit-rules.service` (9 правил, проверено событием чтения `.env`). Удалены `/tmp/pgpass`, `/tmp/pgpass2`, `/tmp/pginfo`, `/tmp/pgpass.py`; дампы `litellm_db` перенесены в `/root/secure_backups` (700, файлы 600). `config.yaml` → 640, `/srv/n8n/.env` → 600. UFW: `deny 1500/tcp`, удалено `allow 5678/tcp`. n8n остановлен и убран из автозапуска (`restart="no"` в `/srv/n8n/docker-compose.yml`, бэкап в `/root`). Исправлен идентификатор SSH-ключа presentstan: ошибочный адрес с домена codoproject.ru → `presentstan@gmail.com` (authorized_keys и документы). Пользователь `presentstan` удалён из LiteLLM (0 токенов/teams); `dgutman` дополнительно удалён из группы `sudo`, пароль заблокирован, shell → `nologin`. **Внимание:** `/tmp/pgpass.py` содержал пароль PostgreSQL в открытом виде — пароль `plegkody` в БД сменён 27.11.2026 в 05:35 (P1.2a): обновлены 7 env-файлов и `.pgpass`, LiteLLM пересоздан (`--force-recreate`), liveliness 200, старый пароль отклоняется; новый — `/root/secure_backups/pg_plegkody_20261127.txt` (600). |
| 27.11.2026 ~05:50 | агент | root (P0) | **Заменён ключ OpenAI в LiteLLM.** Старый ключ отозван оператором; новый записан в credential `metapromt_openai` (`PATCH /credentials`, HTTP 200), контейнер пересоздан (`--force-recreate`). Проверено: `api.openai.com/v1/models` → 200, `v1/embeddings` → 200; `docker logs` — 0 вхождений `sk-proj-`. Значение ключа не печаталось; временный файл на сервере и локальная копия удалены (shred / overwrite+delete). Урок: после PATCH credential нужен рестарт — LiteLLM кэширует старый ключ и отдаёт 401 `token_invalidated`. |
| 07.12.2026 ~10:30 | агент | root (security) | **Ротация SSH-ключа оператора; админ-API v1 закрыт снаружи; LiteLLM v2 установлен.** Новый ключ `plegkody_20261204`; старые `pORa…`/`EwVc…` удалены. Nginx: `/credentials`, `/model*`, `/key*`, `/user*`, `/team*`, `/config*`, `/spend*`, `/version` и `/v1/<то же>` — только 127.0.0.1; снаружи 403, `/v1/*` доступен. v2: `/srv/litellm2`, `127.0.0.1:4001`, DB `litellm_v2`, Docker Secrets; мигрированы users/teams/keys/models (2/20/88/15), статистика не мигрирована. Детали: `docs/security/2026-12-07-rotations-and-litellm-v2.md`. |
| 07.12.2026 ~10:45 | агент | root (cutover) | **LiteLLM v2 cutover; v1 остановлен; дамп БД снят.** Ключи провайдеров заведены только в v2 (`metapromt_openai`, `deepseek_metapromt_1`, `metapromt_perplexity`); старые credentials удалены из v1. Nginx: `/v1/*` → v2 (4001), админ/info/health/version снаружи 403, локально 200; неизвестные пути 404. v1 `litellm` остановлен (БД сохранена), дамп `litellm_db_v1_20261207.dump` (602431960 B, sha256 `5977d299…`), локально `D:\METAPROMPT\backups`. OpenAI 429 (нет кредитов), DeepSeek/Perplexity 200. `llm2` DNS получен; далее — redirect на llm (см. строку ниже). |
| 07.12.2026 ~10:55 | агент | root (endpoint) | **Новый LiteLLM v2 оставлен на `llm.codoproject.ru`; `llm2.codoproject.ru` — 301 redirect на llm (сертификат выпущен, второй API не используется).** Публично на llm: только `/v1/*`; `/credentials`, `/model/*`, `/health`, `/version` → 403; `/` → 404; локально админ/health → 200. DeepSeek через публичный llm → 200; OpenAI — 429 (нет кредитов). |
| 07.12.2026 ~11:00 | агент | root (security) | **Catch-all default_server для wildcard DNS (неизвестные Host/SNI → 444) и проверка OpenAI.** Добавлен `00-default-deny.conf` (80/443, self-signed cert); известные vhost'ы не затронуты. OpenAI после пополнения: embeddings 200, chat gpt-5.4-nano 200. |
| 07.12.2026 ~11:45 | агент | root (security) | **Whitelist API, аудит и мониторинг.** `/v1` на llm: allow 127.0.0.1/::1 + 91.219.151.244/94.198.52.193, deny all (локально 403, прод с ключом 200). Добавлены auditd-правила на `/etc/litellm2/secrets` и конфиги v2; ежедневный отчёт `/var/log/litellm_api_daily.log`; fail2ban ignoreip для прод-IP. Старые v1-секреты удалены с рабочей машины; старые SSH-ключи на prod/ruvds отсутствуют. |
| 07.12.2026 ~11:55 | агент | root (decision) | **Образ v2 оставлен `rollback-local` по решению оператора; апгрейд не выполняется.** Будущий апгрейд — отдельным окном, с бэкапом/откатом и предварительным согласованием. |
| 07.12.2026 ~12:30 | агент | root (providers) | **Recraft credential и фикс #1745.** Создан `metapromt_recraft`, привязан к recraftv3/recraftv4_1/recraftv4_1_flash_v2; генерация изображения → 200. Повтор шага 25814: run 7419 finished, file 30074, content item 1050 → awaiting_publication. Создана задача #1752 (тело ответа прокси в ошибке шага). |
| 10.12.2026 ~14:15 MSK | агент | root (LiteLLM Admin API) | **Добавлена vision-группа `deepseek-v4-flash-vision` (задача #1776).** Причина: распознавание изображений на Platform молча уходило в текстовую модель (OpenRouter 401 + failover), фото кабеля «распознавалось» как гитара. Нативный провайдер `deepseek` вырезает `image_url`, поэтому создан OpenAI-совместимый passthrough (`openai/deepseek-flash` @ `https://api.deepseek.com`, credential `deepseek_metapromt_1`, `supports_vision:true`). Через `POST /model/new` (127.0.0.1:4001), **аддитивно, без рестарта**. Проверено тестовой картинкой: `deepseek-v4-flash-vision` → «A blue triangle…». Детали и правила: `docs/litellm_model_groups.md`. |
| 26.12.2026 ~17:10 | агент | root (доступ) | **Возобновлён доступ Игоря (`presentstan`) на ruvds-de — без root.** По запросу оператора: создан OS-пользователь `presentstan` (uid 1003, shell `/bin/bash`, ключ `presentstan@gmail.com` в `/home/presentstan/.ssh/authorized_keys`, пароль заблокирован; групп кроме собственной нет; sudo/docker нет) и восстановлен LiteLLM-доступ в v2: пользователь `presentstan@gmail.com` роль `proxy_admin`, виртуальный ключ `presentstan_admin`, пароль для входа в UI (SHA-256). Учётные данные записаны только в `/home/presentstan/ACCESS.txt` (600 presentstan; в чат не печатались). Root-ключ не возвращался; nginx basic-auth не возвращался; админ-API v2 — только localhost (UI через SSH-туннель к 127.0.0.1:4001). Проверено: `sudo -l` — запрещено; в группе docker только root; `/etc/litellm2/secrets/*` и `/srv/litellm/.env` недоступны; `/v2/login` → 200; ключ `presentstan_admin` → `/key/list` 200, `/user/info` `proxy_admin`. Детали: `docs/access_presentstan.md`. |
