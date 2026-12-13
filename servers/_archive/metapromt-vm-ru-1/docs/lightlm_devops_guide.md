# DevOps-руководство: Настройка сервера, сетевая безопасность и компоненты (LiteLLM / Platform)

## 1. Общая архитектура

| Компонент | Локация | Порт (внешний) | Порт (localhost) | Доступ |
|---|---|---|---|---|
| **Nginx** | хост | 80, 443 | — | Edge reverse proxy |
| **FastAPI (Backend)** | systemd | — | `127.0.0.1:8000` | только через Nginx |
| **Postgres + AGE + pgvector** | Docker (`metapromt-age`) | — | `127.0.0.1:5455→5432` | только localhost / SSH-туннель |
| **Langfuse Web** | Docker | `0.0.0.0:3000` | — | Nginx `langfuse.metapromt.com` |
| **Langfuse Worker** | Docker | — | `127.0.0.1:3030` | внутр. |
| **Langfuse Postgres** | Docker | — | `127.0.0.1:5432` | внутр. compose-сети |
| **Langfuse ClickHouse** | Docker | — | `127.0.0.1:8123`, `127.0.0.1:9000` | внутр. |
| **Langfuse Redis** | Docker | — | `127.0.0.1:6379` | внутр. |
| **Langfuse MinIO** | Docker | `0.0.0.0:9090→9000` | `127.0.0.1:9091→9001` | внутр. |
| **WordPress (опционально)** | хост (PHP-FPM + MariaDB) | — | — | через Nginx |

**Принцип безопасности**: все сервисы слушают только `127.0.0.1`, наружу — только Nginx (80/443).

---

## 2. Сервер (Production VM)

| Параметр | Значение |
|---|---|
| **IP** | `84.252.143.236` |
| **Домен** | `metapromt.com` (основной) |
| **OS** | Ubuntu 22.04 |
| **Пользователь** | `plegkody` |
| **SSH-ключ** | `~/.ssh/plegkody2` |
| **Репозиторий** | `git@github.com:plegkody/metapromt_platform.git` |
| **Путь на сервере** | `/srv/metapromt/repos/metapromt_platform/` |

### Поддомены (DNS → 84.252.143.236)

| Поддомен | Назначение |
|---|---|
| `portal.metapromt.com` | Портал (UI + API) |
| `metapromt.com` | Корневой домен (редирект / портал) |
| `langfuse.metapromt.com` | Langfuse UI |
| `langfuse.test.metapromt.com` | Langfuse staging-алиас |
| `n8n.metapromt.com` | n8n (если развёрнут) |
| `*.test-blog.metapromt.com` | WordPress multi-tenant (опционально) |

---

## 3. Порты и сетевая безопасность

### Таблица портов (полная)

| Порт | Процесс | Привязка | Комментарий |
|---|---|---|---|
| **80** | nginx | `0.0.0.0` | HTTP (редирект на 443) |
| **443** | nginx | `0.0.0.0` | HTTPS (TLS) |
| **8000** | uvicorn (FastAPI) | `127.0.0.1` | Backend API |
| **3000** | langfuse-web (Docker) | `0.0.0.0` | Langfuse UI (**ВНИМАНИЕ: должно быть `127.0.0.1`**) |
| **3030** | langfuse-worker | `127.0.0.1` | Langfuse worker |
| **5455** | metapromt-age (Docker) | `127.0.0.1` | Postgres+AGE (mapped → container:5432) |
| **5432** | langfuse-postgres (Docker) | `127.0.0.1` | Langfuse Postgres |
| **8123** | clickhouse (Docker) | `127.0.0.1` | ClickHouse HTTP |
| **9000** | clickhouse (Docker) | `127.0.0.1` | ClickHouse native |
| **9090** | minio (Docker) | `0.0.0.0` | MinIO API (**ВНИМАНИЕ: должно быть `127.0.0.1`**) |
| **9091** | minio (Docker) | `127.0.0.1` | MinIO Console |
| **6379** | redis (Docker) | `127.0.0.1` | Redis |

### Аудит портов (команда проверки)

```bash
sudo ss -lntp | sed -n '1p;/\:8000 /p;/\:3000 /p;/\:5455 /p;/\:5432 /p;/\:9090 /p;/\:9000 /p'
```

**Ожидаемый результат**: все сервисы (кроме nginx на 80/443) должны быть на `127.0.0.1`. Сервисы на `0.0.0.0` — нарушение безопасности.

**Известные расхождения на `metapromt-vm-ru-1`** (должны быть исправлены):
- `3000` (Langfuse web) — на `0.0.0.0`, должно быть `127.0.0.1`
- `9090` (MinIO) — на `0.0.0.0`, должно быть `127.0.0.1`

---

## 4. Firewall (UFW)

### Базовые правила

```bash
# Статус
sudo ufw status verbose

# Разрешить только нужное
sudo ufw allow 80/tcp
sudo ufw allow 443/tcp
sudo ufw allow 22/tcp    # SSH

# Включить (осторожно: не закрыть себе SSH!)
sudo ufw enable
```

### Открытие порта только для своего IP (временная миграция / отладка)

```bash
# Вариант A: default policy deny → разрешить свой IP
sudo ufw allow from YOUR_PUBLIC_IP to any port 5455 proto tcp

# Вариант B: default policy allow → сначала запретить всем, потом разрешить себе
sudo ufw deny 5455/tcp
sudo ufw allow from YOUR_PUBLIC_IP to any port 5455 proto tcp
```

### Рекомендуемый доступ к Postgres снаружи: SSH-туннель (без открытия портов)

```powershell
# На локальном Windows 11:
ssh -N -L 5455:127.0.0.1:5455 plegkody@metapromt.com
```

После этого `127.0.0.1:5455` на локальной машине проксируется на Postgres на сервере. Внешний порт не открыт.

---

## 5. Docker-контейнеры

### 5.1 Postgres + Apache AGE + pgvector

**Расположение**: `/srv/metapromt/postgres/docker-compose.yml`

```yaml
services:
  age:
    image: apache/age:latest       # или кастомный с pgvector
    container_name: metapromt-age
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

### Кастомный Dockerfile (AGE + pgvector)

Расположение: `/srv/metapromt/postgres/Dockerfile`

```dockerfile
FROM apache/age:latest

RUN set -eux; \
    apt-get update; \
    apt-get install -y --no-install-recommends \
      ca-certificates git build-essential postgresql-server-dev-18; \
    git clone --depth 1 --branch v0.8.1 https://github.com/pgvector/pgvector.git /tmp/pgvector; \
    cd /tmp/pgvector; \
    make; \
    make install; \
    rm -rf /tmp/pgvector; \
    apt-get purge -y --auto-remove git build-essential postgresql-server-dev-18; \
    rm -rf /var/lib/apt/lists/*
```

### 5.2 Langfuse (self-hosted, полный стек)

**Расположение**: `/srv/metapromt/langfuse/docker-compose.yml`

Состав:
- `langfuse-web` (UI + API, порт 3000)
- `langfuse-worker` (обработка, порт 3030)
- `postgres` (порт 5432)
- `clickhouse` (порты 8123, 9000)
- `redis` (порт 6379)
- `minio` (S3, порты 9000, 9001)

**Важно**: после изменения `.env` нужен `--force-recreate`, не `restart`:
```bash
cd /srv/metapromt/langfuse
docker compose up -d --force-recreate langfuse-web langfuse-worker
```

---

## 6. Systemd-сервисы

### 6.1 `metapromt-api.service` (FastAPI)

```ini
[Unit]
Description=MetaPromt FastAPI
After=network.target

[Service]
User=www-data
Group=www-data
WorkingDirectory=/srv/metapromt/repos/metapromt_platform/be
Environment="PYTHONUNBUFFERED=1"
EnvironmentFile=/srv/metapromt/repos/metapromt_platform/be/.env
ExecStart=/srv/metapromt/repos/metapromt_platform/.venv/bin/uvicorn src.main:app --host 127.0.0.1 --port 8000
Restart=always
RestartSec=2

[Install]
WantedBy=multi-user.target
```

Управление:
```bash
sudo systemctl daemon-reload
sudo systemctl enable --now metapromt-api
sudo systemctl status metapromt-api --no-pager
sudo systemctl restart metapromt-api
```

Логи:
```bash
sudo journalctl -u metapromt-api -n 200 --no-pager
sudo journalctl -u metapromt-api -f
```

---

## 7. Nginx

### 7.1 Портал (`portal.metapromt.com`) — SPA + API proxy

```nginx
server {
    listen 80;
    server_name portal.metapromt.com;

    root /var/www/portal.metapromt.com;
    index index.html;

    client_max_body_size 50m;

    location ^~ /api/ {
        proxy_pass http://127.0.0.1:8000;
        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_read_timeout 300s;
        proxy_send_timeout 300s;
    }

    # SSE streaming (realtime events) — отключить буферизацию
    location ~* /api/v1/organizations/[0-9]+/events/stream$ {
        proxy_pass http://127.0.0.1:8000;
        proxy_http_version 1.1;
        proxy_set_header Connection "";
        proxy_buffering off;
        gzip off;
    }

    location ^~ /assets/ {
        try_files $uri =404;
        expires 30d;
        add_header Cache-Control "public, max-age=2592000, immutable";
    }

    location / {
        try_files $uri $uri/ /index.html;
    }
}
```

### 7.2 Langfuse (`langfuse.metapromt.com`)

```nginx
server {
    listen 80;
    server_name langfuse.metapromt.com;

    client_max_body_size 50m;

    location / {
        proxy_pass http://127.0.0.1:3000;
        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_read_timeout 300s;
        proxy_send_timeout 300s;
    }
}
```

### Управление сайтами Nginx

```bash
# Создать → включить
sudo nano /etc/nginx/sites-available/mysite.com
sudo ln -s /etc/nginx/sites-available/mysite.com /etc/nginx/sites-enabled/
sudo nginx -t
sudo systemctl reload nginx

# TLS
sudo certbot --nginx -d mysite.com
sudo certbot certificates
sudo certbot renew --dry-run
```

**Правило `default`**: `/etc/nginx/sites-available/default` должен быть минимальным. Не привязывайте реальные домены к default — certbot может его перезаписать.

---

## 8. LiteLLM (LLM-прокси / роутер)

### 8.1 Переменные окружения (в `be/.env`)

| Переменная | Назначение | Пример |
|---|---|---|
| `LITELLM_BASE_URL` | Базовый URL LiteLLM прокси | `https://llm.codoproject.ru/v1` |
| `LITELLM_VIRTUAL_KEY` | Виртуальный ключ для маршрутизации моделей | `sk-...` (секрет) |
| `LITELLM_DEFAULT_MODEL` | Модель по умолчанию (пока не используется) | `deepseek-chat` |

**Правило (08.09.2026):** `LITELLM_VIRTUAL_KEY` — это дефолтный ключ, на который
резолвится `virtual_key=DEFAULT` у всех онбординг-организаций (см.
`activate_integrations_v1.py`). Он **должен** указывать на ключ команды
`metapromt_default` в LiteLLM, а **НЕ** на клиентские команды (`metapromt_bullead`,
`metapromt_proclean`, `metapromt_muzzone` и т.п. — это команды отдельных
клиентов/орг, у них свой биллинг). До 08.09.2026 стоял ключ `metapromt_bullead`,
из-за чего весь онбординг шёл в чужую команду; заменён на ключ команды
`metapromt_default` (alias `metapromt_default3`).

### 8.2 Как используется в коде

- `be/src/services/llm/langfuse_service.py` — разрешает LiteLLM-настройки per-org
- `be/src/services/llm/llm_factory.py` — читает ключи из env для фабрики LLM-менеджеров
- `be/src/services/llm/openai_manager.py` — OpenAI-совместимый LLM-менеджер через LiteLLM
- `be/src/services/agents/langchain_executor_service.py` — использует LiteLLM для LangChain-агентов

### 8.3 URL и аутентификация

```
LITELLM_BASE_URL = "https://llm.codoproject.ru/v1"
LITELLM_VIRTUAL_KEY = "sk-..." (виртуальный ключ LiteLLM)
```

LiteLLM работает как OpenAI-совместимый прокси. Backend отправляет запросы на `{LITELLM_BASE_URL}` с заголовком `Authorization: Bearer {LITELLM_VIRTUAL_KEY}`.

---

## 9. Переменные окружения Backend (`be/.env`)

### 9.1 Основные (обязательные)

```env
APP_ENV=production
DEBUG=False
LOG_LEVEL=INFO
```

### 9.2 База данных

```env
POSTGRES_CONNECTION_STRING="postgresql://user:pass@127.0.0.1:5455/dbname"
POSTGRES_SCHEMA="metapromt"       # на VM; локально "platform"
AGE_GRAPH_NAME_PROD=metapromt_graph
AGE_GRAPH_NAME_TEST=metapromt_graph_test
```

### 9.3 Аутентификация (JWT)

```env
AUTH_JWT_SECRET=<base64-32-random-bytes>
AUTH_JWT_ALG=HS256
AUTH_ACCESS_TOKEN_TTL_SECONDS=1800       # 30 минут
AUTH_REFRESH_TOKEN_TTL_SECONDS=1209600   # 14 дней
```

### 9.4 LiteLLM

```env
LITELLM_BASE_URL="https://llm.codoproject.ru/v1"
LITELLM_VIRTUAL_KEY=<секрет>
LITELLM_DEFAULT_MODEL="deepseek/deepseek-v4-flash"
```

### 9.5 Langfuse

```env
LANGFUSE_BASE_URL="http://127.0.0.1:3000"
LANGFUSE_PUBLIC_KEY="pk-lf-..."
LANGFUSE_SECRET_KEY="sk-lf-..."
```

### 9.6 Файловое хранилище (production)

```env
FILE_STORAGE_BASE_DIR="/srv/metapromt/storage/organizations"
BACKUP_STORAGE_BASE_DIR="/srv/metapromt/storage/organizations"
```

### 9.7 Realtime events (SSE между воркерами)

```env
REALTIME_EVENT_BUS=postgres
REALTIME_PG_CHANNEL=platform_realtime_events_v1
```

### 9.8 Документы (inline-изображения)

```env
DOCUMENT_INLINE_IMAGE_MAX_SIZE_MB=20
DOCUMENT_INLINE_IMAGE_CONVERT_TO_WEBP=1
DOCUMENT_INLINE_IMAGE_WEBP_QUALITY=50
```

### 9.9 Bootstrap (авто-создание main org)

```env
DEFAULT_MAIN_ORG_NAME="MainOrg"
DEFAULT_MAIN_ORG_FULL_NAME="Main Organization"
DEFAULT_SUPERADMIN_LOGIN="admin@mainorg.com"
DEFAULT_SUPERADMIN_PASSWORD=<секрет>
```

### 9.10 Генерация секретов

```bash
openssl rand -hex 24      # 48 hex-символов (для паролей)
openssl rand -hex 32      # 64 hex-символа (ENCRYPTION_KEY)
openssl rand -base64 32   # base64-строка (JWT_SECRET, NEXTAUTH_SECRET, SALT)
```

---

## 10. Деплой (процесс обновления production)

### 10.1 Шаги

```bash
# 1. Подключиться
ssh plegkody@metapromt.com

# 2. Обновить код
cd /srv/metapromt/repos/metapromt_platform
sudo -v          # обновить sudo timestamp заранее
git pull

# 3. Дождаться автодеплоя (.githooks/post-merge → scripts/deploy_after_pull.sh)
```

### 10.2 Что делает `deploy_after_pull.sh`

Скрипт **выборочно** пересобирает/перезапускает только то, что изменилось (см.
`docs/dev/deploy_selective_restart.md`). По изменённым путям он выполняет:

1. `pip install -r be/requirements.txt` — только если менялся `be/requirements.txt`
2. `alembic upgrade heads` — только если менялся `be/alembic/**`
3. `npm ci` + `npm run build` — только если менялись файлы UI
4. `rsync --delete ui/dist/ → /var/www/portal.metapromt.com/` — только если менялись файлы UI
5. `systemctl restart metapromt-api` + `metapromt-worker` — только если менялся `be/src/**` (или deps/миграции)
6. Healthcheck `http://127.0.0.1:8000/health` (до 30 попыток × 2с) — после рестарта backend

Docs-only коммит не запускает ни одного из этих шагов. Полный деплой принудительно:
`./scripts/deploy_after_pull.sh --force`.

### 10.3 Настройка автодеплоя (один раз)

```bash
cd /srv/metapromt/repos/metapromt_platform
chmod +x scripts/deploy_after_pull.sh .githooks/post-merge
git config core.hooksPath .githooks
```

### 10.4 Ручной деплой (если hook не сработал)

```bash
cd /srv/metapromt/repos/metapromt_platform
./scripts/deploy_after_pull.sh
```

### 10.5 Жёсткая синхронизация (локальные изменения теряются)

```bash
cd /srv/metapromt/repos/metapromt_platform
git fetch origin
git reset --hard origin/main
./scripts/deploy_after_pull.sh
```

---

## 11. Файловое хранилище

### Структура на production

```
/srv/metapromt/storage/organizations/    ← FILE_STORAGE_BASE_DIR (HDD)
├── <org_folder>/files/
│   ├── images/documents/2026/05/<uuid>.webp
│   ├── exports/
│   └── chat_uploads/
├── <org_folder>/backups/                ← BACKUP_STORAGE_BASE_DIR (org-бэкапы)
└── ...
```

### Права

```bash
sudo mkdir -p /srv/metapromt/storage/organizations
sudo chown -R www-data:www-data /srv/metapromt/storage/organizations
```

### Бэкапы

```
/srv/metapromt/storage/organizations/<org_folder>/backups/<backup_id>/
```

Ежедневные pg_dump (`backup-postgres.sh`, `backup-n8n.sh`) — в `/srv/metapromt/storage/data/postgres-backups/`.

Полная раскладка дисков (SSD vs HDD): `metapromt_infra: servers/_archive/metapromt-vm-ru-1/docs/storage_layout.md`.
```

### Права на `be/.env` (рекомендуемая схема)

```bash
sudo chown root:www-data /srv/metapromt/repos/metapromt_platform/be/.env
sudo chmod 640 /srv/metapromt/repos/metapromt_platform/be/.env
```

---

## 12. PostgreSQL + Apache AGE + pgvector

### Подключение

```bash
# Внутри контейнера
docker exec -it metapromt-age sh -lc 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB"'

# Проверка расширений
docker exec -it metapromt-age sh -lc 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -c "select extname, extversion from pg_extension;"'
```

### Создание БД и ролей (изоляция компонентов)

```sql
CREATE ROLE metapromt_app LOGIN PASSWORD 'STRONG_PASSWORD';
CREATE DATABASE metapromt_app OWNER metapromt_app;

-- Расширения в каждой БД
CREATE EXTENSION IF NOT EXISTS age;
CREATE EXTENSION IF NOT EXISTS vector;
```

### Бэкап / восстановление

```bash
# Бэкап
docker exec -t metapromt-age pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" | gzip > "/srv/metapromt/backups/${POSTGRES_DB}_$(date +%d.%m.%Y).sql.gz"

# Восстановление
gunzip -c "/srv/metapromt/backups/<file>.sql.gz" | docker exec -i metapromt-age psql -U "$POSTGRES_USER" -d "$POSTGRES_DB"
```

### Обновление контейнера

```bash
cd /srv/metapromt/postgres
docker compose pull
docker compose up -d
docker image prune -f
```

### `search_path` (важно для AGE)

```sql
ALTER DATABASE <имя_бд> SET search_path TO <app_schema>, ag_catalog, "$user", public;
```

---

## 13. Langfuse

### `.env` — обязательные переменные

```env
NEXTAUTH_URL=https://langfuse.metapromt.com
POSTGRES_USER=langfuse
POSTGRES_PASSWORD=<HEX_48>
POSTGRES_DB=langfuse
DATABASE_URL=postgresql://langfuse:<PASS>@postgres:5432/langfuse
NEXTAUTH_SECRET=<BASE64_32>
SALT=<BASE64_32>
ENCRYPTION_KEY=<HEX_64>   # ровно 64 hex-символа
CLICKHOUSE_USER=clickhouse
CLICKHOUSE_PASSWORD=<HEX_48>
REDIS_AUTH=<HEX_48>
MINIO_ROOT_USER=minio
MINIO_ROOT_PASSWORD=<HEX_48>
LANGFUSE_S3_EVENT_UPLOAD_ACCESS_KEY_ID=minio
LANGFUSE_S3_EVENT_UPLOAD_SECRET_ACCESS_KEY=<то же, что MINIO_ROOT_PASSWORD>
LANGFUSE_S3_EVENT_UPLOAD_ENDPOINT=http://minio:9000
LANGFUSE_S3_EVENT_UPLOAD_FORCE_PATH_STYLE=true
LANGFUSE_S3_MEDIA_UPLOAD_ACCESS_KEY_ID=minio
LANGFUSE_S3_MEDIA_UPLOAD_SECRET_ACCESS_KEY=<то же, что MINIO_ROOT_PASSWORD>
LANGFUSE_S3_MEDIA_UPLOAD_ENDPOINT=http://minio:9000
LANGFUSE_S3_MEDIA_UPLOAD_FORCE_PATH_STYLE=true
```

### MinIO ↔ Langfuse S3

**Критично**: Без корректного S3 трейсы не появятся в UI (0 traces).

**Правило**: одно значение для:
- `MINIO_ROOT_PASSWORD`
- `LANGFUSE_S3_EVENT_UPLOAD_SECRET_ACCESS_KEY`
- `LANGFUSE_S3_MEDIA_UPLOAD_SECRET_ACCESS_KEY`
- `LANGFUSE_S3_BATCH_EXPORT_SECRET_ACCESS_KEY`

**Симптомы несовпадения**:
- Langfuse UI: «you don't have any traces yet»
- Логи: `Failed to upload JSON to S3`, `signature we calculated does not match`
- Python SDK: `Internal Server Error` при `flush()`

**Диагностика**:
```bash
cd /srv/metapromt/langfuse
set -a && source .env && set +a
docker compose exec -T langfuse-web sh -c \
  'test "$LANGFUSE_S3_EVENT_UPLOAD_SECRET_ACCESS_KEY" = "'"$LANGFUSE_S3_EVENT_UPLOAD_SECRET_ACCESS_KEY"'" \
  && echo EVENT_SECRET_MATCH=yes || echo EVENT_SECRET_MATCH=no'
```

Если `no` — `docker compose up -d --force-recreate langfuse-web langfuse-worker`

### Проверка traces в ClickHouse

```bash
docker exec langfuse-clickhouse-1 clickhouse-client -q 'SELECT count() FROM traces'
```

### Redis: `vm.overcommit_memory`

```bash
sudo sysctl vm.overcommit_memory=1
echo 'vm.overcommit_memory = 1' | sudo tee /etc/sysctl.d/99-redis-overcommit.conf
sudo sysctl --system
```

---

## 14. Диагностика и быстрые проверки

### Общий статус

```bash
hostname
docker ps --format "table {{.Names}}\t{{.Status}}\t{{.Ports}}"
systemctl status nginx --no-pager
sudo systemctl status metapromt-api --no-pager
curl -fsS "http://127.0.0.1:8000/health"
curl -I "https://portal.metapromt.com"
```

### Порты (аудит)

```bash
sudo ss -lntp
```

### Что падало

```bash
systemctl --failed
sudo journalctl -p err -n 100 --no-pager
```

### Ресурсы

```bash
df -h
free -h
uptime
```

### Если что-то не работает

| Симптом | Проверить |
|---|---|
| Backend недоступен | `systemctl status metapromt-api`, `journalctl -u metapromt-api -n 200` |
| UI не грузится | `ls -la /var/www/portal.metapromt.com`, `tail /var/log/nginx/portal.error.log` |
| Upload 500 | `FILE_STORAGE_BASE_DIR` и права `www-data` |
| Миграции не применяются | права на `be/.env`; `alembic current` |
| Langfuse 0 traces | MinIO/S3 секреты (см. §13), `--force-recreate` |
| Nginx ошибка | `sudo nginx -t`, `journalctl -u nginx -n 200` |
| Postgres недоступен | `docker logs --tail=200 metapromt-age` |

---

## 15. Чеклист развёртывания новой VM

1. Ubuntu 22.04: `apt update && apt upgrade`
2. Nginx + Certbot
3. Docker Engine + Compose plugin
4. Postgres+AGE (Docker): `/srv/metapromt/postgres/docker-compose.yml`
5. Langfuse (Docker): `/srv/metapromt/langfuse/docker-compose.yml` + `.env`
6. Python 3.11 + venv: `/srv/metapromt/repos/metapromt_platform/.venv`
7. Клонировать репозиторий: `git clone git@github.com:plegkody/metapromt_platform.git`
8. Создать `be/.env` (секреты, БД, LiteLLM, Langfuse)
9. Node.js >= 22 для сборки UI
10. `npm ci && npm run build` в `ui/`
11. `rsync ui/dist/ → /var/www/portal.metapromt.com/`
12. Systemd units: `metapromt-api.service`, `metapromt-worker.service`
13. Nginx sites: portal, langfuse, admin
14. TLS: `certbot --nginx` для всех доменов
15. Файловое хранилище: `/srv/metapromt/storage/organizations` (владелец `www-data`), HDD
16. Настроить `post-merge` hook для автодеплоя
17. Firewall: UFW — только 80, 443, 22
18. Проверить порты: `sudo ss -lntp` — всё на `127.0.0.1` кроме nginx
19. Healthcheck: `curl http://127.0.0.1:8000/health`
20. Smoke-test: открыть `https://portal.metapromt.com`
