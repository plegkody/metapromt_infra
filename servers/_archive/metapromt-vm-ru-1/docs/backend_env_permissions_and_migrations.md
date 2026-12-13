# Backend `be/.env`, пользователи процессов и Alembic на `metapromt-vm-ru-1`

Этот документ фиксирует **корневую причину** типичных сбоев на VM: миграции не применяются, импорт бэкапа падает из‑за schema drift, а `alembic current` у деплой‑пользователя падает с `PermissionError` на `be/.env`.

## Роли и процессы (что от чего зависит)

| Что | Пользователь ОС | Откуда берётся конфиг |
|-----|-----------------|------------------------|
| **systemd `metapromt-api`** | `www-data` | `EnvironmentFile=/srv/metapromt/repos/metapromt_platform/be/.env` |
| **Ручной `alembic` / post-merge deploy** | часто `plegkody` (или CI) | должен **прочитать** тот же `be/.env` или получить те же переменные окружения |
| **Код при импорте** (`alembic/env.py` → `get_postgres_schema_name` → …) | тот, кто запустил процесс | читает `POSTGRES_*` из окружения; модуль БД делает best-effort `load_dotenv_safely()` |

Важно: **`EnvironmentFile=` в systemd не требует**, чтобы `www-data` открывал файл через Python `dotenv` — systemd читает файл от root и передаёт переменные в процесс. Поэтому API может работать, даже если **интерактивный** деплой‑пользователь **не может** прочитать `be/.env`.

## Рекомендуемая модель прав на `be/.env` (безопасно и предсказуемо)

Цель:

- секреты **не world-readable**;
- **`www-data`** (API) читает конфиг;
- **деплой‑пользователь** может читать конфиг для `scripts/deploy_after_pull.sh` и ручного `alembic`.

Практичный вариант:

```bash
sudo chown root:www-data /srv/metapromt/repos/metapromt_platform/be/.env
sudo chmod 640 /srv/metapromt/repos/metapromt_platform/be/.env
sudo usermod -aG www-data plegkody
```

После добавления в группу — **новая SSH‑сессия** (`newgrp www-data` или перелогин).

Проверка:

```bash
groups
test -r /srv/metapromt/repos/metapromt_platform/be/.env && echo readable
```

Альтернатива (если деплой‑пользователя **нельзя** вводить в `www-data`): оставить права как есть и полагаться на **`scripts/deploy_after_pull.sh`**, который при необходимости запускает `alembic upgrade head` от **`www-data`** через `sudo` (см. скрипт в репозитории).

## Org-scoped file storage (`FILE_STORAGE_BASE_DIR`) — production VM

### Проблема (симптом на portal)

- `POST /api/v1/organizations/{org_id}/files` → **500 Internal Server Error** при загрузке inline-картинок в документ (или любых org-scoped файлов).
- В `journalctl -u metapromt-api`:

```text
PermissionError: [Errno 13] Permission denied: '.../be/data/<org_folder>'
```

**Корневая причина:** значение по умолчанию `FILE_STORAGE_BASE_DIR="data"` разрешается в `be/data/` **внутри git checkout**. Checkout принадлежит deploy-пользователю, а **`metapromt-api` работает от `www-data`** и не может создавать каталоги организаций (`<org_folder>/files/...`).

Локально upload часто работает, потому что API запускается от того же пользователя, что владеет репозиторием.

### Каноничная схема на VM (вне git checkout)

| Что | Путь / значение |
|-----|-----------------|
| Корень хранилища | `/srv/metapromt/storage/organizations` (HDD, `FILE_STORAGE_BASE_DIR`) |
| Файл org на диске | `{FILE_STORAGE_BASE_DIR}/<org_folder>/files/<relative_path>` |
| Пример inline-картинки документа | `.../plegkody/files/images/documents/2026/05/<uuid>.webp` |
| Владелец каталога | `www-data:www-data` |

`be/data/` в checkout **оставляем** для seed/test fixtures и dev-артефактов; **runtime uploads на production не пишем туда**.

> С 01.09.2026 org-файлы и org-бэкапы вынесены на отдельный HDD (`/srv/metapromt/storage`). Подробная раскладка: `metapromt_infra: servers/_archive/metapromt-vm-ru-1/docs/storage_layout.md`.

### Bootstrap (один раз на VM / при поднятии нового окружения)

```bash
sudo mkdir -p /srv/metapromt/storage/organizations
sudo chown -R www-data:www-data /srv/metapromt/storage/organizations
```

В `be/.env` на сервере (абсолютный путь обязателен):

```env
FILE_STORAGE_BASE_DIR="/srv/metapromt/storage/organizations"
BACKUP_STORAGE_BASE_DIR="/srv/metapromt/storage/organizations"
```

Перезапуск API после изменения `.env`:

```bash
sudo systemctl restart metapromt-api metapromt-worker
```

Если `restart` «зависает» на долгих SSE-подключениях (`Waiting for connections to close`), дождитесь или принудительно:

```bash
sudo systemctl kill -s SIGKILL metapromt-api
sudo systemctl start metapromt-api
```

### Проверка после деплоя / смены `FILE_STORAGE_BASE_DIR`

```bash
# 1) Значение в .env
grep FILE_STORAGE /srv/metapromt/repos/metapromt_platform/be/.env
grep BACKUP_STORAGE /srv/metapromt/repos/metapromt_platform/be/.env

# 2) www-data может создавать org-подкаталог
sudo -u www-data mkdir -p /srv/metapromt/storage/organizations/_write_test
sudo -u www-data rmdir /srv/metapromt/storage/organizations/_write_test

# 3) API поднялся (на VM health на localhost:8000, не на корне portal)
curl -sS http://127.0.0.1:8000/health

# 4) Функционально: в portal — Edit документ → вставить картинку → Save → reload → картинка видна
```

### Чеклист для **следующего** деплоя / новой VM

1. Создать `/srv/metapromt/storage/organizations` с владельцем **`www-data`** (см. bootstrap выше).
2. В production `be/.env` задать **`FILE_STORAGE_BASE_DIR="/srv/metapromt/storage/organizations"`** и **`BACKUP_STORAGE_BASE_DIR="/srv/metapromt/storage/organizations"`** (не `"data"`).
3. Не делать `chown www-data` на весь git checkout — только на `/srv/metapromt/storage/organizations/`.
4. После правки `.env` — **`systemctl restart metapromt-api metapromt-worker`**.
5. Прогнать проверку записи от `www-data` и smoke upload в portal.
6. Убедиться, что **бэкапы** включают `/srv/metapromt/storage/` (org files и org backups не в git).

### Миграция со старого `be/data/` (если файлы уже были на диске)

Если org-scoped файлы уже лежали под `be/data/<org_folder>/files/...`, перенесите дерево в новый корень (с сохранением структуры `<org_folder>/files/...`), затем переключите `FILE_STORAGE_BASE_DIR` и перезапустите API:

```bash
# пример: осторожно, только если в старом каталоге есть production uploads
sudo rsync -a /srv/metapromt/repos/metapromt_platform/be/data/ \
  /srv/metapromt/storage/organizations/
sudo chown -R www-data:www-data /srv/metapromt/storage/organizations
```

На `metapromt-vm-ru-1` (22.05.2026) production uploads ранее не работали (`files` в БД было 0), поэтому достаточно было bootstrap + смены `.env`. Миграция на HDD (файлы + org-бэкапы + pg_dump) выполнена 01.09.2026, см. `storage_layout.md`.

## Crawl4AI cache directory (`CRAWL4_AI_BASE_DIRECTORY`) — production VM

### Проблема (симптом)

- Web scraping workflow steps (`step.web.scrape.collect_structure.v1`, `step.web.scrape.scrape_pages.v1`) падают с `PermissionError`:
  ```
  [Errno 13] Permission denied: '/var/www/.crawl4ai'
  ```

**Корневая причина:** Crawl4AI хранит внутренний кэш (SQLite БД, download cache, логи, профили браузера) в `.crawl4ai/` под домашним каталогом пользователя ОС (`Path.home()`). На VM API запущен от `www-data`, чей home — `/var/www`, но `www-data` не имеет прав записи в `/var/www/`.

### Каноничная схема на VM

| Что | Путь / значение |
|-----|-----------------|
| Корень кэша Crawl4AI | `/srv/metapromt/platform_data/.crawl4ai` |
| Владелец каталога | `www-data:www-data` |

Каталог `.crawl4ai` создаётся следующей командой:

```bash
sudo mkdir -p /srv/metapromt/platform_data/.crawl4ai
sudo chown www-data:www-data /srv/metapromt/platform_data/.crawl4ai
```

В `be/.env` на сервере (абсолютный путь обязателен):

```env
CRAWL4_AI_BASE_DIRECTORY="/srv/metapromt/platform_data"
```

Crawl4AI добавляет `.crawl4ai/` к указанному пути: итоговый кэш будет в `/srv/metapromt/platform_data/.crawl4ai/`.

Перезапуск API после изменения `.env`:

```bash
sudo systemctl restart metapromt-api metapromt-worker
```

### Чеклист для следующего деплоя / новой VM

1. Создать `/srv/metapromt/platform_data/.crawl4ai` с владельцем `www-data`.
2. В production `be/.env` задать `CRAWL4_AI_BASE_DIRECTORY="/srv/metapromt/platform_data"`.
3. Перезапустить `metapromt-api` и `metapromt-worker`.

## Playwright browser binaries (`PLAYWRIGHT_BROWSERS_PATH`) — production VM

### Проблема (симптом)

- Web scraping workflow steps падают с ошибкой:
  ```
  BrowserType.launch: Executable doesn't exist at /var/www/.cache/ms-playwright/chromium_headless_shell-1234/chrome-headless-shell-linux64/chrome-headless-shell
  ```

**Корневая причина:** Crawl4AI использует Playwright для рендеринга страниц. Playwright по умолчанию хранит бинарники браузеров (Chromium, FFmpeg) в `~/.cache/ms-playwright/`. Для `www-data` это `/var/www/.cache/ms-playwright/`, но директория не существует и `www-data` не имеет прав записи в `/var/www/`.

### Каноничная схема на VM

| Что | Путь / значение |
|-----|-----------------|
| Бинарники Playwright | `/srv/metapromt/platform_data/playwright_browsers` |
| Владелец каталога | `www-data:www-data` |

Браузеры устанавливаются **однократно** следующей командой:

```bash
sudo mkdir -p /srv/metapromt/platform_data/playwright_browsers
sudo chown www-data:www-data /srv/metapromt/platform_data/playwright_browsers
sudo -u www-data PLAYWRIGHT_BROWSERS_PATH=/srv/metapromt/platform_data/playwright_browsers \
  /srv/metapromt/repos/metapromt_platform/.venv/bin/python -m playwright install chromium
```

В `be/.env` на сервере (абсолютный путь обязателен):

```env
PLAYWRIGHT_BROWSERS_PATH="/srv/metapromt/platform_data/playwright_browsers"
```

### Чеклист для следующего деплоя / новой VM

1. Создать `/srv/metapromt/platform_data/playwright_browsers` с владельцем `www-data`.
2. Установить браузеры Playwright командой выше.
3. В production `be/.env` задать `PLAYWRIGHT_BROWSERS_PATH="/srv/metapromt/platform_data/playwright_browsers"`.
4. Перезапустить `metapromt-api` и `metapromt-worker`.

## Realtime (SSE) и кросс‑воркерный event bus через Postgres (`REALTIME_EVENT_BUS=postgres`)

### Проблема, которую решает

На локальной машине realtime обновления статусов импорта могут работать «из коробки», потому что backend часто запущен **в одном процессе**.

На VM backend обычно запускается **несколькими воркерами/процессами** (gunicorn/uvicorn workers). Если event bus in-memory, то:

- SSE‑подписка (стрим `/events/stream`) может жить в одном воркере;
- импорт бэкапа и публикация событий прогресса — в другом;
- события **не пересекают границу процессов**, поэтому UI не видит обновления «в реальном времени».

Решение в проекте: event bus умеет включать **Postgres LISTEN/NOTIFY fan‑out**, чтобы события расходились между всеми воркерами.

### Что добавить в `be/.env` на VM

Минимально достаточно:

```env
# Realtime event bus fan-out across multiple backend workers.
REALTIME_EVENT_BUS=postgres
```

Опционально (если нужно отделить каналы разных инстансов/окружений на одной БД):

```env
# Postgres NOTIFY channel name (optional).
REALTIME_PG_CHANNEL=platform_realtime_events_v1
```

Важно:

- `REALTIME_EVENT_BUS=postgres` использует **тот же** `POSTGRES_CONNECTION_STRING`, что и приложение.
- Если `REALTIME_EVENT_BUS` **не задан**, то fan-out автоматически включается только для `APP_ENV` в `{production, prod, staging}`.
  - Если хотите жёстко зафиксировать поведение на VM — задавайте `REALTIME_EVENT_BUS=postgres` явно.

### Требования к Postgres / правам роли

Для LISTEN/NOTIFY обычно не нужны специальные grant’ы, достаточно:

- роль должна уметь **подключаться** к БД (обычный `CONNECT`);
- роль должна иметь возможность выполнять `SELECT pg_notify(...)` (в стандартной конфигурации Postgres это разрешено по умолчанию).

Если доступ в БД сильно ограничен политиками/REVOKE, ориентируйтесь на минимальную проверку:

```sql
-- Должно выполняться без ошибок под тем же пользователем, что в POSTGRES_CONNECTION_STRING
LISTEN platform_realtime_events_v1;
SELECT pg_notify('platform_realtime_events_v1', '{"ping":true}');
```

### Нюанс: PgBouncer / pooling

Если между приложением и Postgres стоит PgBouncer:

- **transaction pooling** несовместим с LISTEN/NOTIFY (LISTEN — это session‑state).
- Нужен **session pooling** для backend‑подключений, либо подключение к Postgres напрямую (обходя PgBouncer) именно для realtime.

### Нюанс: Nginx и SSE буферизация

Даже при работающем Postgres fan‑out nginx может «склеивать» чанки SSE. В бэкенде выставляется заголовок `X-Accel-Buffering: no`, но на nginx стороне рекомендуется явно отключить буферизацию для SSE‑стрима.

Минимальный паттерн для location, который проксирует `/api/v1/.../events/stream`:

```nginx
location ~* /api/v1/organizations/[0-9]+/events/stream$ {
    proxy_pass http://127.0.0.1:8000;
    proxy_http_version 1.1;
    proxy_set_header Connection "";
    proxy_buffering off;
    gzip off;
}
```

## Доступ к коду и venv для `www-data`

Команда `sudo -u www-data ... cd /srv/metapromt/repos/.../be` требует, чтобы каталоги на пути имели **execute** для «others» или чтобы `www-data` был владельцем/группой каталога. Если `alembic` падает с «Permission denied» на `cd`, проверьте права на цепочку каталогов от `/srv` до репозитория (часто достаточно `chmod o+rx` на `repos` и checkout, либо `chgrp www-data` + `chmod g+rx`).

## Когда и как проверять Alembic

1. **После каждого `git pull` / деплоя**, до проверки импорта бэкапов миграции должны быть применены.
   - Если вы запускаете **`scripts/deploy_after_pull.sh`**, отдельно `alembic upgrade head` **не нужен**: скрипт сам делает шаг «Applying backend database migrations» (читает `be/.env` или поднимает Alembic от `www-data`, см. скрипт).
   - Ручной `alembic upgrade head` из `be/` имеет смысл только если вы **не** пользуетесь этим скриптом (другой пайплайн деплоя, разовая правка БД).
2. Проверка в БД — **используйте имя схемы из `POSTGRES_SCHEMA`** (на VM это может быть не `platform`, например `metapromt`):

```sql
SELECT version_num FROM <app_schema>.alembic_version LIMIT 1; 
```

3. Если таблицы нет после «успешного» `upgrade head` (RC=0, в логе есть “Running upgrade …”) — см. раздел ниже про откат транзакции.

### Симптом: `alembic` завершился с 0, но в БД нет `alembic_version` / нет DDL (исправлено в репозитории)

**Причина (SQLAlchemy 2.x):** если в `env.py` до `with context.begin_transaction():` выполнялся любой SQL (в т.ч. `SET search_path`), соединение уже в транзакции (autobegin). Alembic считает это «внешней» транзакцией и при выходе из `connect()` откатывает все изменения.

**Исправление:** в актуальном `be/alembic/env.py` порядок такой: `context.configure(...)` → `with context.begin_transaction():` → `SET search_path` → `context.run_migrations()`. После обновления кода на сервере достаточно обычного деплоя с миграциями (`deploy_after_pull.sh` или ручной `alembic upgrade head`), затем проверьте `<app_schema>.alembic_version`.

### Результаты проверки на `metapromt-vm-ru-1` (зафиксировано после анализа)

| Шаг | Ожидание |
|-----|----------| 
| Права на `be/.env` | `root:www-data`, `640`; деплой‑пользователь в группе `www-data` **или** миграции через `sudo -u www-data` (см. `deploy_after_pull.sh`) |
| `FILE_STORAGE_BASE_DIR` (production) | `/srv/metapromt/storage/organizations`, владелец `www-data`; в `be/.env` **абсолютный** путь, не `"data"` |
| `BACKUP_STORAGE_BASE_DIR` (production) | `/srv/metapromt/storage/organizations` (HDD); каталоги бэкапов `<org>/backups/<backup_id>/` |
| `CRAWL4_AI_BASE_DIRECTORY` (production) | `/srv/metapromt/platform_data`, владелец каталога `.crawl4ai` — `www-data`; в `be/.env` **абсолютный** путь |
| Запись org files | `sudo -u www-data mkdir` под `storage/organizations/<org_folder>/files/...` без `Permission denied` |
| `search_path` БД | `ALTER DATABASE <имя_бд> SET search_path TO <app_schema>, ag_catalog, "$user", public;` — через `TO` и перечисление схем, не одной строкой в кавычках |
| После фикса `env.py` | `SELECT version_num FROM <app_schema>.alembic_version LIMIT 1;` возвращает head; в `entity_embedding_values_*` есть `org_id` после миграции `20260325_0001` |

После выката версии с исправленным `be/alembic/env.py` на сервере имеет смысл дописать сюда одну строку: фактический `version_num` и дата проверки.

## Связь с ошибкой импорта `entity_embedding_values_*` / `org_id`

Если `alembic_version` отсутствует или ревизия ниже head, на сервере может остаться старая DDL без `org_id` в таблицах `entity_embedding_values_*`. Импорт бэкапа тогда закономерно падает с **schema mismatch**. Исправление — **применить миграции**, а не «обходить» импортом.

## См. также

- `metapromt_infra: servers/_archive/metapromt-vm-ru-1/docs/postgres_age_setup.md` — `search_path` для AGE (`ALTER DATABASE ... SET search_path TO ...`).
- `docs/dev/db_migrations_alembic.md` — общий workflow Alembic в проекте.
- `scripts/deploy_after_pull.sh` — установка зависимостей, миграции, деплой UI, рестарт сервисов.
