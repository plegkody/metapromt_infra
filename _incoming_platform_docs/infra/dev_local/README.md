# Полный локальный запуск Platform на Windows 11 — README / runbook

Этот документ — **единая пошаговая инструкция** для локального запуска всей текущей системы на **Windows 11** с чистой машины.

Цель инструкции:
- установить и настроить все базовые инструменты;
- поднять локальные инфраструктурные компоненты;
- запустить backend, UI, admin panel и workflow-окружение;
- объяснить, **что именно вы делаете и зачем**, чтобы инструкция была понятна новичку.

В этой схеме локально поднимаются следующие компоненты:
- **PostgreSQL + Apache AGE + pgvector** в Docker Desktop;
- **Langfuse** в Docker Desktop;
- **Backend** на FastAPI;
- **Admin panel** на Streamlit;
- **UI** на React/Vite;
- **Temporal dev server** для workflow-части;
- **Temporal worker** из backend-кода.

---

## Что в итоге должно работать

После выполнения всех шагов у вас должны быть доступны:
- backend: `http://127.0.0.1:8000`
- backend healthcheck: `http://127.0.0.1:8000/health`
- UI: `http://127.0.0.1:5173`
- admin panel: `http://127.0.0.1:8502`
- Langfuse UI: `http://127.0.0.1:3000`
- Temporal UI: `http://127.0.0.1:8233`
- Postgres + Apache AGE + pgvector: `127.0.0.1:5455`

---

## 0) Что нужно установить на компьютер заранее

Ниже — список того, что действительно нужно для локальной разработки.

### Обязательные компоненты

1. **Git for Windows**
   - Нужен, чтобы клонировать репозиторий и обновлять код.
   - Сайт: [https://git-scm.com/download/win](https://git-scm.com/download/win)

2. **Docker Desktop**
   - Нужен для локального запуска:
     - Postgres + Apache AGE
     - Langfuse и его внутренних сервисов
   - Сайт: [https://www.docker.com/products/docker-desktop/](https://www.docker.com/products/docker-desktop/)

3. **Python 3.11.x**
   - Для backend и admin panel.
   - Рекомендуется именно **Python 3.11**, потому что проект ориентирован на него.
   - Сайт: [https://www.python.org/downloads/windows/](https://www.python.org/downloads/windows/)

4. **Node.js 22 LTS**
   - Для UI.
   - В проекте есть зависимости, которым нужен современный Node.js; для локальной работы безопасный выбор — **Node 22 LTS**.
   - Сайт: [https://nodejs.org/](https://nodejs.org/)

5. **Temporal CLI**
   - Нужен для локального запуска Temporal dev server.
   - Без него workflow-часть системы будет неполной.
   - Сайт: [https://docs.temporal.io/cli](https://docs.temporal.io/cli)

### Очень желательно

6. **Cursor / VS Code**
   - Для комфортной работы с кодом и `.env` файлами.

7. **Windows Terminal**
   - Не обязателен, но удобен, потому что вам понадобится несколько терминалов одновременно.

8. **pgAdmin 4**
   - Не обязателен.
   - Полезен, если хотите смотреть базу через GUI, а не через `psql`.

### Что такое `.env` файлы и зачем они нужны

В проекте активно используются **`.env` файлы**.

Это обычные текстовые файлы с переменными окружения, например:

```env
POSTGRES_CONNECTION_STRING=postgresql://user:password@127.0.0.1:5455/platform
LANGFUSE_BASE_URL=http://127.0.0.1:3000
ADMIN_PANEL_PORT=8502
```

Их смысл:
- хранить локальные настройки;
- не зашивать секреты прямо в код;
- позволять каждому разработчику иметь свою локальную конфигурацию.

Важно:
- `.env` файлы **не должны коммититься в git**, если в них есть реальные пароли и ключи;
- шаблоны вида `*.example` можно коммитить, реальные `.env` — нет.

---

## 1) Подготовка Windows 11

### 1.1 Установите Git for Windows

После установки проверьте в PowerShell:

```powershell
git --version
```

Если команда отвечает версией — всё в порядке.

### 1.2 Установите Docker Desktop

После установки:
- запустите Docker Desktop;
- дождитесь, пока он полностью поднимется;
- убедитесь, что backend Docker использует Linux containers;
- если Docker попросит включить WSL2 / Virtualization — согласитесь и завершите настройку.

Проверка:

```powershell
docker version
docker compose version
docker ps
```

Если команды не работают:
- Docker Desktop не запущен;
- не завершена инициализация WSL2;
- Windows virtualization отключена в BIOS/UEFI.

### 1.3 Установите Python 3.11

Во время установки Python на Windows:
- включите опцию **Add Python to PATH**;
- включите **Python Launcher (`py`)**.

Проверка:

```powershell
py --list
py -3.11 --version
python --version
```

Если `python` не находится, но `py -3.11` работает — это нормально. В этой инструкции можно опираться на `py -3.11`.

### 1.4 Установите Node.js 22 LTS

Проверка:

```powershell
node -v
npm -v
```

### 1.5 Установите Temporal CLI

Удобный способ для Windows:

```powershell
$tempDir = "$env:USERPROFILE\Downloads\temporal-cli"
New-Item -ItemType Directory -Force -Path $tempDir | Out-Null

$zipPath = Join-Path $tempDir "temporal-cli.zip"
Invoke-WebRequest "https://temporal.download/cli/archive/latest?platform=windows&arch=amd64" -OutFile $zipPath
Expand-Archive $zipPath -DestinationPath $tempDir -Force
```

После этого:
- найдите `temporal.exe` в распакованной папке;
- добавьте эту папку в `PATH` Windows;
- откройте новый PowerShell.

Проверка:

```powershell
temporal --version
```

### 1.6 Если PowerShell блокирует активацию venv

Это частая ситуация на Windows.

Если команда `Activate.ps1` запрещена, есть два корректных варианта:

1. Вообще не активировать окружение, а запускать Python напрямую:

```powershell
.\.venv\Scripts\python.exe -m pip --version
```

2. Один раз разрешить локальные скрипты текущему пользователю:

```powershell
Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
```

Если вы не уверены, используйте первый вариант: он самый простой и безопасный.

---

## 2) Клонирование репозитория

Если репозиторий у вас ещё не скачан:

```powershell
cd D:\DEV
git clone <URL_ВАШЕГО_РЕПОЗИТОРИЯ> platform
cd D:\DEV\platform
```

Если репозиторий уже лежит в `D:\DEV\platform`, просто перейдите в него:

```powershell
cd D:\DEV\platform
```

---

## 3) Рекомендуемая структура локальных папок

Чтобы не смешивать код и локальную инфраструктуру, удобно использовать такие директории:

- репозиторий: `D:\DEV\platform`
- локальный Postgres + AGE: `D:\DEV\platform\.local\postgres_age`
- локальный Langfuse: `D:\DEV\platform\.local\langfuse`

Создание папок:

```powershell
New-Item -ItemType Directory -Force -Path "D:\DEV\platform\.local\postgres_age" | Out-Null
New-Item -ItemType Directory -Force -Path "D:\DEV\platform\.local\langfuse" | Out-Null
```

---

## 4) PostgreSQL + Apache AGE + pgvector (Docker Desktop)

Это основная база данных проекта.

Apache AGE нужен для graph-функциональности поверх Postgres.
**pgvector** нужен для векторного (семантического) поиска и обязателен для работы eval-алгоритмов `semantic_v1` и производных.

### 4.1 Создайте `.env` для Postgres + AGE

Файл:

`D:\DEV\platform\.local\postgres_age\.env`

Пример содержимого:

```env
POSTGRES_USER=postgres
POSTGRES_PASSWORD=CHANGE_ME_STRONG_PASSWORD
POSTGRES_DB=platform
HOST_PORT=5455
```

Комментарий:
- `HOST_PORT=5455` выбран специально, чтобы не конфликтовать с другими локальными Postgres;
- `POSTGRES_DB=platform` соответствует dev-схеме проекта;
- пароль замените на свой.

### 4.2 Создайте `Dockerfile` и `docker-compose.yml`

Для установки pgvector поверх `apache/age` нужна сборка кастомного образа.

**`Dockerfile`** (в той же папке):

```dockerfile
FROM apache/age:latest

RUN set -eux; \
    apt-get update; \
    apt-get install -y --no-install-recommends \
      ca-certificates \
      git \
      build-essential \
      postgresql-server-dev-all; \
    git clone --depth 1 --branch v0.8.1 https://github.com/pgvector/pgvector.git /tmp/pgvector; \
    cd /tmp/pgvector; \
    make; \
    make install; \
    rm -rf /tmp/pgvector; \
    apt-get purge -y --auto-remove git build-essential; \
    rm -rf /var/lib/apt/lists/*
```

**`docker-compose.yml`**:

```yaml
services:
  age:
    build:
      context: .
    image: platform/age-pgvector:local
    container_name: platform-age
    restart: unless-stopped
    ports:
      - "127.0.0.1:${HOST_PORT:-5455}:5432"
    environment:
      POSTGRES_USER: "${POSTGRES_USER}"
      POSTGRES_PASSWORD: "${POSTGRES_PASSWORD}"
      POSTGRES_DB: "${POSTGRES_DB}"
    volumes:
      - age_data:/var/lib/postgresql
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U ${POSTGRES_USER} -d ${POSTGRES_DB}"]
      interval: 10s
      timeout: 5s
      retries: 10

volumes:
  age_data:
```

### 4.3 Соберите и запустите контейнер

```powershell
cd D:\DEV\platform\.local\postgres_age
docker compose build --no-cache
docker compose up -d
docker ps
```

Проверка логов:

```powershell
docker logs --tail=200 platform-age
```

Если контейнер попал в цикл рестартов:

```powershell
cd D:\DEV\platform\.local\postgres_age
docker compose down -v
docker compose up -d
```

### 4.4 Подключитесь к базе внутри контейнера

```powershell
docker exec -it platform-age sh -lc 'psql -d "$POSTGRES_DB" -U "$POSTGRES_USER"'
```

### 4.5 Включите Apache AGE и pgvector в базе

Внутри `psql` выполните:

```sql
CREATE EXTENSION IF NOT EXISTS age;
CREATE EXTENSION IF NOT EXISTS vector;
ALTER DATABASE platform SET session_preload_libraries = 'age';
-- Put the application schema first, then AGE catalog, then defaults.
-- For this project in local dev, the app schema is typically `platform` (see `POSTGRES_SCHEMA`).
-- Use `SET search_path TO ...` (comma-separated identifiers), not one big single-quoted string.
ALTER DATABASE platform SET search_path TO platform, ag_catalog, "$user", public;
\q
```

Комментарий:
- `CREATE EXTENSION` включает AGE в конкретной БД;
- `ALTER DATABASE ... session_preload_libraries` избавляет от ручного `LOAD 'age'` при каждом новом подключении;
- имя базы здесь `platform`, потому что мы именно так её создали в `.env`.

Проверка (после переподключения):

```sql
SHOW search_path;
SELECT current_schema();
```

### 4.6 Быстрая проверка, что AGE реально работает

Снова войдите в `psql`:

```powershell
docker exec -it platform-age sh -lc 'psql -d "$POSTGRES_DB" -U "$POSTGRES_USER"'
```

И выполните:

```sql
SELECT create_graph('platform_graph');
\q
```

Если граф уже существует, это не критично: значит вы уже запускали этот шаг раньше.

---

## 5) Langfuse (self-hosted в Docker Desktop)

Langfuse в этом проекте нужен для:
- observability LLM-вызовов;
- хранения и получения prompt-ов;
- API-ключей для backend-интеграции.

### 5.1 Важный принцип

Langfuse на Windows **не ставится как отдельная desktop-программа**.

Здесь он запускается как **Docker Compose-проект** из нескольких контейнеров:
- `langfuse-web`
- `langfuse-worker`
- `postgres`
- `redis`
- `clickhouse`
- `minio`

### 5.2 Подготовьте папку

```powershell
cd D:\DEV\platform\.local\langfuse
```

### 5.3 Возьмите официальный `docker-compose.yml`

Самый надёжный путь:
- взять официальный `docker-compose.yml` из репозитория Langfuse;
- положить его в `D:\DEV\platform\.local\langfuse\docker-compose.yml`.

Источник:
- [https://github.com/langfuse/langfuse/blob/main/docker-compose.yml](https://github.com/langfuse/langfuse/blob/main/docker-compose.yml)

### 5.4 Создайте `.env` для Langfuse

Файл:

`D:\DEV\platform\.local\langfuse\.env`

Минимально нужно задать и заменить все значения `CHANGEME`:
- `POSTGRES_PASSWORD`
- `NEXTAUTH_SECRET`
- `SALT`
- `ENCRYPTION_KEY`
- `REDIS_AUTH`
- `CLICKHOUSE_PASSWORD`
- `MINIO_ROOT_PASSWORD`
- `NEXTAUTH_URL`

Для локальной машины обычно:
- `NEXTAUTH_URL=http://127.0.0.1:3000`

#### Генерация секретов в PowerShell

**NEXTAUTH_SECRET** или `SALT`:

```powershell
$bytes = New-Object byte[] 32
[Security.Cryptography.RandomNumberGenerator]::Fill($bytes)
[Convert]::ToBase64String($bytes)
```

**ENCRYPTION_KEY**:

```powershell
$bytes = New-Object byte[] 32
[Security.Cryptography.RandomNumberGenerator]::Fill($bytes)
($bytes | ForEach-Object { $_.ToString("x2") }) -join ""
```

Комментарий:
- `ENCRYPTION_KEY` должен быть длиной **64 hex-символа**;
- значения должны быть длинными и случайными;
- не храните такие секреты в коммитах.

### 5.5 Запустите Langfuse

```powershell
cd D:\DEV\platform\.local\langfuse
docker compose up -d
docker compose ps
```

Логи:

```powershell
docker compose logs --tail=200 langfuse-web
docker compose logs --tail=200 langfuse-worker
```

Первый старт может занять несколько минут, потому что поднимаются миграции и внутренние сервисы.

### 5.6 Первый вход в Langfuse

Откройте:

`http://127.0.0.1:3000`

Дальше:
1. создайте пользователя;
2. создайте организацию;
3. создайте проект;
4. откройте настройки проекта;
5. создайте **API credentials**;
6. сохраните:
   - `LANGFUSE_PUBLIC_KEY`
   - `LANGFUSE_SECRET_KEY`

Эти ключи понадобятся для `be/.env`.

---

## 6) Backend (Python, FastAPI)

### 6.1 Создайте виртуальное окружение

Из директории `be/`:

```powershell
cd D:\DEV\platform\be
py -3.11 -m venv .venv
```

### 6.2 Установите Python-зависимости

Вариант без активации venv:

```powershell
cd D:\DEV\platform\be
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Вариант с активацией:

```powershell
cd D:\DEV\platform\be
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

Если activation не работает, используйте первый вариант.

### 6.3 Создайте `be/.env`

В проекте есть шаблон:

`D:\DEV\platform\be\.env.dev.example`

Скопируйте его в рабочий `.env`:

```powershell
cd D:\DEV\platform\be
Copy-Item ".env.dev.example" ".env"
```

### 6.4 Что обязательно исправить в `be/.env`

Проверьте и заполните минимум следующие переменные:

```env
APP_ENV=development
DEBUG=True
LOG_LEVEL=INFO

ADMIN_PANEL_PORT=8502

AGE_GRAPH_NAME_PROD=platform_graph
AGE_GRAPH_NAME_TEST=platform_graph_test

POSTGRES_CONNECTION_STRING="postgresql://postgres:CHANGE_ME_STRONG_PASSWORD@127.0.0.1:5455/platform"
POSTGRES_SCHEMA="platform"

AUTH_JWT_SECRET=CHANGE_ME_BASE64_32

DEFAULT_MAIN_ORG_NAME=CHANGE_ME_MAIN_ORG_NAME
DEFAULT_MAIN_ORG_FULL_NAME=CHANGE_ME_MAIN_ORG_FULL_NAME
DEFAULT_MAIN_ORG_SHORT_NAME=change-me-main-org
DEFAULT_MAIN_ORG_FOLDER_NAME=CHANGE_ME_MAIN_ORG_FOLDER
DEFAULT_SUPERADMIN_LOGIN=change_me_superadmin@example.com
DEFAULT_SUPERADMIN_PASSWORD=CHANGE_ME_SUPERADMIN_PASSWORD
DEFAULT_SUPERADMIN_FIRST_NAME=Platform
DEFAULT_SUPERADMIN_LAST_NAME=Superadmin

LANGFUSE_BASE_URL="http://127.0.0.1:3000"
LANGFUSE_PUBLIC_KEY=pk-lf-CHANGE_ME
LANGFUSE_SECRET_KEY=sk-lf-CHANGE_ME

TEMPORAL_SERVER_ADDRESS=127.0.0.1:7233
TEMPORAL_TASK_QUEUE=platform-workflows
```

Комментарий по ключевым полям:
- `POSTGRES_CONNECTION_STRING` должен указывать на **ваш локальный Docker Postgres** на порту `5455`;
- `POSTGRES_SCHEMA=platform` — это dev-схема;
- `LANGFUSE_PUBLIC_KEY` и `LANGFUSE_SECRET_KEY` берутся из UI Langfuse после его запуска;
- `TEMPORAL_SERVER_ADDRESS=127.0.0.1:7233` нужен для workflow-части;
- `DEFAULT_*` переменные нужны для bootstrap главной организации и супер-админа.

### 6.5 Инициализация схемы базы (обязательно перед первым запуском)

На **чистой** базе `alembic upgrade head` сам по себе падает: baseline-ревизия пустая, а миграции
делают `ALTER TABLE` по таблицам, которых ещё нет. Базовые таблицы создаёт `init_schema()` в
репозиториях, поэтому сначала нужно инициализировать схему, затем применить миграции.

Из директории `be/` выполните:

```powershell
cd D:\DEV\platform\be
.\.venv\Scripts\python.exe -m src.scripts.init_dev_schema
```

Скрипт: создаёт схему → создаёт базовые таблицы → вставляет главную организацию и супер-админа →
применяет `alembic upgrade heads`. Повторный запуск безопасен (идемпотентен).

Подробнее: `docs/dev/db_migrations_alembic.md`.

### 6.6 Запуск backend

Из директории `be/`:

```powershell
cd D:\DEV\platform\be
.\.venv\Scripts\python.exe -m uvicorn src.main:app --reload --host 127.0.0.1 --port 8000
```

После запуска проверьте:

`http://127.0.0.1:8000/health`

---

## 7) Admin panel (Streamlit)

Admin panel использует те же Python-зависимости и тот же `be/.env`.

Запуск:

```powershell
cd D:\DEV\platform\be
.\.venv\Scripts\python.exe -m src.admin_panel.run_admin_panel
```

По умолчанию panel слушает:

`http://127.0.0.1:8502`

Порт берётся из:

`ADMIN_PANEL_PORT` в `be/.env`

---

## 8) UI (React/Vite)

### 8.1 Установите npm-зависимости

```powershell
cd D:\DEV\platform\ui
npm install
```

### 8.2 Запустите dev-сервер UI

```powershell
cd D:\DEV\platform\ui
$env:VITE_BACKEND_TARGET="http://127.0.0.1:8000"
npm run dev
```

Комментарий:
- Vite по умолчанию поднимет UI обычно на `http://127.0.0.1:5173`;
- запросы на `/api` будут проксироваться на backend;
- backend к этому моменту уже должен быть запущен.

---

## 9) Temporal dev server и worker

Workflow-часть системы требует **двух процессов**:
- Temporal dev server;
- Temporal worker из backend-кода.

### 9.1 Запустите Temporal dev server

В отдельном терминале:

```powershell
temporal server start-dev --ip 127.0.0.1 --port 7233
```

После старта Temporal UI будет доступен по адресу:

`http://127.0.0.1:8233`

### 9.2 Запустите Temporal worker

В ещё одном отдельном терминале:

```powershell
cd D:\DEV\platform\be
.\.venv\Scripts\python.exe -m src.services.workflows.temporal.worker
```

Комментарий:
- если Temporal server не поднят, worker не сможет подключиться;
- worker использует `TEMPORAL_SERVER_ADDRESS` и `TEMPORAL_TASK_QUEUE` из `be/.env`.

---

## 10) Рекомендуемый порядок запуска всех компонентов

Чтобы не путаться, удобно держать отдельный терминал на каждый процесс.

### Терминал 1 — Postgres + AGE

```powershell
cd D:\DEV\platform\.local\postgres_age
docker compose up -d
```

### Терминал 2 — Langfuse

```powershell
cd D:\DEV\platform\.local\langfuse
docker compose up -d
```

### Терминал 3 — backend

```powershell
cd D:\DEV\platform\be
.\.venv\Scripts\python.exe -m uvicorn src.main:app --reload --host 127.0.0.1 --port 8000
```

### Терминал 4 — admin panel

```powershell
cd D:\DEV\platform\be
.\.venv\Scripts\python.exe -m src.admin_panel.run_admin_panel
```

### Терминал 5 — Temporal dev server

```powershell
temporal server start-dev --ip 127.0.0.1 --port 7233
```

### Терминал 6 — Temporal worker

```powershell
cd D:\DEV\platform\be
.\.venv\Scripts\python.exe -m src.services.workflows.temporal.worker
```

### Терминал 7 — UI

```powershell
cd D:\DEV\platform\ui
$env:VITE_BACKEND_TARGET="http://127.0.0.1:8000"
npm run dev
```

---

## 11) Полная первая проверка после запуска

### 11.1 Проверка Docker-контейнеров

```powershell
docker ps
```

Ожидаемо вы увидите:
- `platform-age`
- набор контейнеров Langfuse

### 11.2 Проверка backend

Откройте:

`http://127.0.0.1:8000/health`

Ожидаемо:

```json
{"status":"ok"}
```

### 11.3 Проверка UI

Откройте:

`http://127.0.0.1:5173`

### 11.4 Проверка admin panel

Откройте:

`http://127.0.0.1:8502`

### 11.5 Проверка Langfuse

Откройте:

`http://127.0.0.1:3000`

### 11.6 Проверка Temporal

Откройте:

`http://127.0.0.1:8233`

---

## 12) Если что-то не работает

Ниже — самые частые причины проблем на локальной Windows-машине.

### 12.1 Docker Desktop не стартует

Проверьте:
- Docker Desktop действительно запущен;
- WSL2 установлен;
- virtualization включена;
- нет корпоративных ограничений/антивируса, блокирующего Docker.

### 12.2 Не создаётся venv или не ставятся Python-пакеты

Проверьте:
- установлен именно Python 3.11;
- работает `py -3.11 --version`;
- вы запускаете команды из `D:\DEV\platform\be`.

### 12.3 `Activate.ps1` заблокирован

Используйте прямой запуск:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

### 12.4 UI не стартует или ругается на Node

Проверьте:

```powershell
node -v
npm -v
```

Если версия Node старая — поставьте **Node 22 LTS**.

### 12.5 Backend не подключается к БД

Проверьте:
- запущен ли `platform-age`;
- совпадает ли пароль в:
  - `D:\DEV\platform\.local\postgres_age\.env`
  - `D:\DEV\platform\be\.env`
- включён ли `age` extension в БД `platform`.

### 12.6 Backend стартует, но LLM/Langfuse функции не работают

Проверьте:
- Langfuse реально открыт на `http://127.0.0.1:3000`;
- в `be/.env` прописаны:
  - `LANGFUSE_BASE_URL`
  - `LANGFUSE_PUBLIC_KEY`
  - `LANGFUSE_SECRET_KEY`
- ключи взяты из **вашего проекта** в Langfuse UI.

### 12.7 Workflow-часть не работает

Проверьте:
- Temporal dev server запущен;
- worker запущен;
- в `be/.env` указан:
  - `TEMPORAL_SERVER_ADDRESS=127.0.0.1:7233`
  - `TEMPORAL_TASK_QUEUE=platform-workflows`

### 12.8 Порты заняты

В этой локальной схеме используются:
- `3000` — Langfuse UI
- `5455` — Postgres + AGE
- `7233` — Temporal server
- `8233` — Temporal UI
- `8000` — backend
- `8502` — admin panel
- `5173` — UI

Если какой-то порт уже занят, сначала остановите конфликтующий процесс, а не меняйте всё сразу во всех местах.

---

## 13) Быстрая памятка: что запускать каждый день

Если всё уже один раз настроено, то в обычный рабочий день вам обычно нужно:

1. Запустить Docker Desktop.
2. Поднять Postgres + AGE:

```powershell
cd D:\DEV\platform\.local\postgres_age
docker compose up -d
```

3. Поднять Langfuse:

```powershell
cd D:\DEV\platform\.local\langfuse
docker compose up -d
```

4. Запустить backend:

```powershell
cd D:\DEV\platform\be
.\.venv\Scripts\python.exe -m uvicorn src.main:app --reload --host 127.0.0.1 --port 8000
```

5. Запустить admin panel:

```powershell
cd D:\DEV\platform\be
.\.venv\Scripts\python.exe -m src.admin_panel.run_admin_panel
```

6. Запустить Temporal dev server:

```powershell
temporal server start-dev --ip 127.0.0.1 --port 7233
```

7. Запустить worker:

```powershell
cd D:\DEV\platform\be
.\.venv\Scripts\python.exe -m src.services.workflows.temporal.worker
```

8. Запустить UI:

```powershell
cd D:\DEV\platform\ui
$env:VITE_BACKEND_TARGET="http://127.0.0.1:8000"
npm run dev
```

---

## 14) Что в этой инструкции важно помнить

- **Docker Desktop обязателен**, потому что без него не поднимутся Postgres + AGE и Langfuse.
- **Python 3.11 обязателен** для backend-части.
- **Node.js 22 LTS обязателен или очень желателен** для UI.
- **Temporal CLI обязателен**, если вы хотите запускать workflow-часть локально, а не только API/UI.
- **`.env` файлы — обязательная часть локальной конфигурации**.
- **Langfuse нужно не просто поднять, но и один раз открыть в браузере, создать проект и выпустить API keys**.
- **backend, worker, admin panel и UI — это отдельные процессы**, они не стартуют автоматически одной командой.

---

## 15) Источники, из которых собрана эта инструкция

Этот README собран и унифицирован на основе следующих документов проекта:
- `be/README.md`
- `docs/infra/dev_local/postgres_age_setup.md`
- `docs/infra/dev_local/langfuse.md`
- `docs/infra/metapromt_vm_ru_1/full_bootstrap_runbook.md`

Он предназначен именно для **локального запуска на Windows 11**, а не для серверного деплоя.
