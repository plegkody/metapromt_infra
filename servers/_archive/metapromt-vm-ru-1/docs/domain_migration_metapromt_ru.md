## Цель и границы миграции

Нужно перенести **основные функции системы** с домена **`metapromt.com`** на **`metapromt.ru`**.

**Исключение (НЕ переносим):**

- **Тестовый WordPress контур клиента** остаётся на текущем домене: `*.test-blog.metapromt.com`.
  - Это включает существующие сайты вида `rocketwork.test-blog.metapromt.com` и любые другие tenant-поддомены под `test-blog.metapromt.com`.

Важно по фактам из репозитория:

- В кодовой базе и инфраструктурных документах используется домен **`metapromt.com`** (без второй буквы `p`), а упоминаний `metaprompt.com` в репозитории не найдено.

## Что именно переезжает на `metapromt.ru`

По текущему runbook и структуре VM, “основные функции” описаны как:

- **Портал (UI + API same-origin)**: `portal.metapromt.com` → Nginx раздаёт статику UI и проксирует `/api/*` на FastAPI (`127.0.0.1:8000`).
- **Admin panel (Streamlit)**: `admin.metapromt.com` → Nginx проксирует на Streamlit (`127.0.0.1:8502` по умолчанию). *(устарело — 19.09.2026 admin panel удалён с сервера: nginx-сайт `admin.metapromt.com`, systemd-юнит и код `be/src/admin_panel/` удалены; перенос `admin.*` на `.ru` более не требуется)*
- **Langfuse (self-hosted)**: `langfuse.metapromt.com` → Nginx проксирует на Langfuse Web (`127.0.0.1:3000`).
- **n8n (если используется/будет использоваться)**: `n8n.metapromt.com` → Nginx проксирует на `127.0.0.1:5678` (пример из док).
- Опциональные test/staging алиасы (если реально используются): `langfuse.test.metapromt.com` и (в будущем) `portal.test.metapromt.com`.

Задача миграции на `metapromt.ru` означает: создать эквивалентные публичные хостнеймы на `.ru` и переключить канонические URL в сервисах, которые генерируют абсолютные ссылки/колбэки.

## Список DNS-записей, которые нужно завести в панели `metapromt.ru`

Ниже — список **минимально необходимых** поддоменов для переноса основных функций на `.ru`.
Везде целевой IP — публичный IP VM: `84.252.143.236`.

### Обязательные (prod)

- `A` **`metapromt.ru`** → `84.252.143.236`
  - Рекомендуется, даже если вы будете редиректить на `portal.metapromt.ru`.
- `A` **`portal.metapromt.ru`** → `84.252.143.236`
- `A` **`admin.metapromt.ru`** → `84.252.143.236`
- `A` **`langfuse.metapromt.ru`** → `84.252.143.236`

### Если используется n8n

- `A` **`n8n.metapromt.ru`** → `84.252.143.236`

### Опционально (staging/test алиасы)

Если вы реально используете test/staging домены:

- `A` **`langfuse.test.metapromt.ru`** → `84.252.143.236`
- `A` **`portal.test.metapromt.ru`** → `84.252.143.236`

### Что НЕ нужно делать для WordPress

Чтобы WordPress-контур остался на `.com`, **не создавайте** записи вида:

- `test-blog.metapromt.ru`
- `*.test-blog.metapromt.ru`

И не переносите существующие `*.test-blog.metapromt.com`: они продолжают резолвиться на эту VM по старым DNS-записям `.com`.

## Нужно ли менять код

### Backend (FastAPI)

По текущему коду:

- Refresh token cookie ставится без явного `domain=...` (cookie получается **host-only**) и используется через `credentials: 'include'` в UI.
- UI по архитектуре работает **same-origin** с backend через `/api` на том же hostname.

Следствие:

- **Код менять не требуется** для переноса `portal.*` на новый домен.
- Пользователи после переезда просто будут заново логиниться на новом домене (старые cookies на `.com` не “переедут” на `.ru` — это нормально).

Когда код/настройки понадобятся (не часть текущей задачи, но важно знать):

- Если вы захотите разделить домены, например `portal.metapromt.ru` (UI) и `api.metapromt.ru` (API), тогда потребуется:
  - CORS настройки (разрешить origin UI),
  - cookie настройки (domain/path/samesite/secure) и/или альтернативная схема refresh.

### UI (React)

В UI нет жёсткой привязки к `metapromt.com`: запросы строятся относительно `window.location.origin`.
Значит **код UI менять не нужно** для смены домена портала, если сохраняется same-origin схема.

## Что нужно поменять в настройках и компонентах (по шагам)

Ниже последовательность сделана так, чтобы:

- не трогать WordPress на `.com`,
- подготовить `.ru` параллельно,
- затем переключить трафик на `.ru` без даунтайма (кроме короткого момента обновления DNS/сертификатов).

### Шаг 0. Зафиксировать “что остаётся на `.com`”

Оставляем без изменений:

- Nginx конфиги/сертификаты для `*.test-blog.metapromt.com` и конкретных сайтов клиентов.
- DNS зоны `.com` для `*.test-blog.metapromt.com`.

Если у вас есть другие “не-WordPress” сервисы на `.com`, которые вы НЕ хотите оставлять, то их позже либо:

- редиректим на `.ru`, либо
- прекращаем публиковать.

### Шаг 1. Создать DNS записи для `.ru`

В панели управления доменом `metapromt.ru` создайте записи из раздела “Список DNS-записей…”.
Дождитесь, пока `A` записи начнут резолвиться (обычно минуты, иногда до нескольких часов).

### Шаг 2. Добавить новые Nginx vhost’ы для `.ru`

На VM нужно создать аналоги существующих конфигов, но для доменов `.ru`.

Минимальный набор новых site-файлов (рекомендуемая схема “один hostname → один файл”):

- `/etc/nginx/sites-available/portal.metapromt.ru`
- `/etc/nginx/sites-available/admin.metapromt.ru`
- `/etc/nginx/sites-available/langfuse.metapromt.ru`
- (опционально) `/etc/nginx/sites-available/n8n.metapromt.ru`
- (опционально) `/etc/nginx/sites-available/metapromt.ru` (редирект на `portal.metapromt.ru` или раздача того же портала)

Что важно сохранить:

- upstream’ы должны остаться localhost-only:
  - FastAPI: `127.0.0.1:8000`
  - Streamlit: `127.0.0.1:8502`
  - Langfuse web: `127.0.0.1:3000`
  - n8n: `127.0.0.1:5678`
- Для портала (UI) в `.ru` поменять **root** директорию раздачи статики на новую:
  - было: `/var/www/portal.metapromt.com`
  - станет: `/var/www/portal.metapromt.ru`

Проверка перед включением:

- `sudo nginx -t`
- затем `sudo systemctl reload nginx`

### Шаг 3. Выпустить TLS сертификаты Let’s Encrypt для `.ru`

После того, как DNS уже смотрит на VM и Nginx vhost’ы подняты на 80 порту, выпустите сертификаты:

- `portal.metapromt.ru`
- `admin.metapromt.ru`
- `langfuse.metapromt.ru`
- (опционально) `metapromt.ru`
- (опционально) `n8n.metapromt.ru`

Рекомендация:

- Выпускайте сертификаты **по одному vhost’у** (по одному домену или логически группируя), чтобы `certbot` “приклеивался” к правильному site-файлу и не портил `default`.

Проверки:

- `sudo certbot certificates`
- `sudo certbot renew --dry-run`

### Шаг 4. Переключить Langfuse на новый канонический URL

Langfuse (NextAuth) использует `NEXTAUTH_URL` для редиректов и callback’ов.
Если вы публикуете Langfuse на `.ru`, обновите на VM:

- файл: `/srv/metapromt/langfuse/.env`
- переменная: `NEXTAUTH_URL=https://langfuse.metapromt.ru`

Применить изменения:

- `cd /srv/metapromt/langfuse && docker compose up -d`

Также проверьте backend env (на VM), чтобы он ссылался на корректный base URL Langfuse:

- файл: `/srv/metapromt/repos/metapromt_platform/be/.env`
- переменная: `LANGFUSE_BASE_URL=https://langfuse.metapromt.ru`

### Шаг 5. (Если используется) переключить n8n на новый домен

Если n8n реально запущен и используется с вебхуками, на стороне n8n надо обновить внешние URL:

- `N8N_HOST="n8n.metapromt.ru"`
- `N8N_PROTOCOL="https"`
- `WEBHOOK_URL="https://n8n.metapromt.ru/"`

Параллельно убедиться, что Nginx vhost `n8n.metapromt.ru` проксирует на `127.0.0.1:5678`.

### Шаг 6. Переложить production UI в новую директорию и включить новый портал

Портал на `.ru` должен раздавать UI из `/var/www/portal.metapromt.ru`.

В репозитории deploy-скрипт по умолчанию использует старую директорию:

- `scripts/deploy_after_pull.sh` содержит `UI_DEPLOY_DIR="${UI_DEPLOY_DIR:-/var/www/portal.metapromt.com}"`

Чтобы выложить UI на новый домен без правок кода/скрипта:

- запускайте deploy с переменной окружения:
  - `UI_DEPLOY_DIR=/var/www/portal.metapromt.ru ./scripts/deploy_after_pull.sh`

Или вручную после `npm run build`:

- `sudo rsync -a --delete <repo>/ui/dist/ /var/www/portal.metapromt.ru/`
- `sudo chown -R www-data:www-data /var/www/portal.metapromt.ru`

### Шаг 7. Решить судьбу старых `.com` хостнеймов (редиректы), не ломая WordPress

Рекомендуемая политика:

- `portal.metapromt.com` → 301 на `portal.metapromt.ru` (если хотите перевести пользователей).
- `admin.metapromt.com` → 301 на `admin.metapromt.ru` (если хотите перевести админов).
- `langfuse.metapromt.com` → 301 на `langfuse.metapromt.ru` (если хотите, но аккуратно с `NEXTAUTH_URL`).
- `metapromt.com` (apex) → 301 на `metapromt.ru` или сразу на `portal.metapromt.ru`.

При этом:

- `*.test-blog.metapromt.com` (WordPress) **не трогаем** и не редиректим.

### Шаг 8. Проверки после переезда

С VM (или с вашей машины) проверьте:

- Портал:
  - `curl -I "https://portal.metapromt.ru"`
  - `curl -I "https://portal.metapromt.ru/api/v1/health"` (или `/health`, в зависимости от конфигурации портала)
- Admin panel:
  - `curl -I "https://admin.metapromt.ru"`
- Langfuse:
  - `curl -I "https://langfuse.metapromt.ru"`
- Что WordPress остался работать на `.com`:
  - `curl -I "https://rocketwork.test-blog.metapromt.com"`

Проверки на VM:

- `sudo nginx -t`
- `sudo systemctl reload nginx`
- `sudo certbot renew --dry-run`
- `sudo ss -lntp` (публичными должны быть только `:80`/`:443`; приложения — на `127.0.0.1`)

## Где в репозитории уже есть привязки к домену (для ориентира)

Это места, где `metapromt.com` явно встречается в текущем репозитории и может служить “шаблоном” для `.ru`:

- Runbook и Nginx примеры: `metapromt_infra: servers/_archive/metapromt-vm-ru-1/docs/full_bootstrap_runbook.md`, `metapromt_infra: servers/_archive/metapromt-vm-ru-1/docs/nginx_and_wp.md`
- Пример prod vhost портала: `metapromt_infra: servers/_archive/metapromt-vm-ru-1/docs/server_files/etc_nginx_sites_available/portal.metapromt.com`
- Langfuse env template: `metapromt_infra: servers/_archive/metapromt-vm-ru-1/docs/server_files/srv/metapromt/langfuse/.env.example` (переменная `NEXTAUTH_URL`)
- Деплой UI: `scripts/deploy_after_pull.sh` (дефолтный `UI_DEPLOY_DIR`)
- Архитектурное правило UI: `.cursor/rules/ui-architecture.mdc` (упоминание “shared portal domain”)

## Короткое резюме (самое важное)

- Главная работа — **DNS + Nginx vhost’ы + сертификаты** для `.ru`.
- В коде backend/UI домен не “зашит” критично для same-origin схемы — **код менять не требуется**.
- Для Langfuse обязательно обновить `NEXTAUTH_URL` на `.ru`, если Langfuse “публичный” на `.ru`.
- WordPress `*.test-blog.metapromt.com` остаётся на `.com`: **не переносим и не создаём** аналогичные записи на `.ru`.

