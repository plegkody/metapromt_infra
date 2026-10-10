### Цель
Сделать **стандартную self-hosted установку Langfuse как отдельного компонента** (Docker Compose: `langfuse-web` + `langfuse-worker` + Postgres + ClickHouse + Redis + MinIO), чтобы ваш Python-бэкенд мог:
- **получать (скачивать) промпты** по имени/лейблу/версии,
- **создавать/обновлять промпты**,
- **слать трейсы/спаны/генерации** (observability).

Основано на официальном compose-файле Langfuse: `https://github.com/langfuse/langfuse/blob/main/docker-compose.yml` (в docs он же используется).

---
---

### 2) Подготовьте отдельную папку компонента
Например:
- `D:\DEV\langfuse\` (или `D:\DEV\platform\infra\langfuse\`, если хотите хранить рядом с репо)

Внутри держите минимум:
- `docker-compose.yml` (официальный)
- `.env` (секреты/настройки; шаблон в репо: `docs/infra/dev_local/langfuse.env.example`)

На VM (prod): шаблон `docs/infra/metapromt_vm_ru_1/server_files/srv/metapromt/langfuse/.env.example` → `/srv/metapromt/langfuse/.env`.

---

### 3) Возьмите официальный `docker-compose.yml`
Варианты:
- **просто скопировать** содержимое из `https://raw.githubusercontent.com/langfuse/langfuse/main/docker-compose.yml`
- или `git clone https://github.com/langfuse/langfuse.git` и взять их `docker-compose.yml`

В compose уже правильно сделано для “отдельного компонента”:
- наружу открыт **только UI** `3000:3000`
- Postgres/Redis/ClickHouse прибинжены к `127.0.0.1` (не доступны извне)
- MinIO S3 endpoint наружу на `9090` (нужно для blob storage; в compose так задумано)

---

### 4) Создайте `.env` и замените все `# CHANGEME`
В compose помечены чувствительные значения. Минимально важно поменять:
- **Postgres**: `POSTGRES_PASSWORD` (и при желании `POSTGRES_USER/DB`)
- **Langfuse auth/crypto**: `NEXTAUTH_SECRET`, `SALT`, `ENCRYPTION_KEY`
- **Redis**: `REDIS_AUTH`
- **ClickHouse**: `CLICKHOUSE_PASSWORD`
- **MinIO**: `MINIO_ROOT_PASSWORD`
- **URL**: `NEXTAUTH_URL` (локально `http://127.0.0.1:3000`, если будете открывать UI на этой машине)

#### Как сгенерировать секреты в PowerShell (криптостойко)
**NEXTAUTH_SECRET** (base64, 32 байта):
```powershell
$bytes = New-Object byte[] 32
[Security.Cryptography.RandomNumberGenerator]::Fill($bytes)
[Convert]::ToBase64String($bytes)
```

**ENCRYPTION_KEY** (hex, 32 байта = 64 hex-символа):
```powershell
$bytes = New-Object byte[] 32
[Security.Cryptography.RandomNumberGenerator]::Fill($bytes)
($bytes | ForEach-Object { $_.ToString("x2") }) -join ""
```

`SALT` тоже сделайте длинным случайным (можно так же base64).

#### Переменные .env: что можно оставить для PROD, что нужно обязательно поменять

См. `docs/infra/dev_local/langfuse.env.example` (локально копируйте в `.local/langfuse/.env`). Итог по переменным:

**Обязательно перегенерить / задать заново на PROD (секреты и идентификаторы):**

| Переменная | Зачем менять |
|------------|----------------|
| `NEXTAUTH_URL` | Должен указывать на реальный URL прода (например `https://langfuse.example.com`). Иначе OAuth и ссылки из уведомлений будут вести на localhost. |
| `POSTGRES_PASSWORD` | Дефолт `postgres` недопустим в продакшене. Задайте длинный случайный пароль. |
| `NEXTAUTH_SECRET` | Подпись сессий. Любая утечка даёт подделку сессий. Обязательно сгенерировать новый (например `openssl rand -base64 32`). |
| `SALT` | Соль для хеширования API-ключей. Обязательно свой случайный значение (например `openssl rand -base64 32`). |
| `ENCRYPTION_KEY` | Шифрование чувствительных данных. Должен быть ровно 64 hex-символа. Сгенерировать: `openssl rand -hex 32`. На PROD использовать новый ключ, не из примера. |
| `CLICKHOUSE_PASSWORD` | Дефолт `clickhouse` недопустим в продакшене. Задайте свой пароль. |
| `REDIS_AUTH` | Пароль Redis. Дефолт известен из примеров — на PROD обязателен свой сильный пароль. |
| `MINIO_ROOT_PASSWORD` | Пароль MinIO. На PROD — свой сильный пароль. |
| `LANGFUSE_S3_EVENT_UPLOAD_SECRET_ACCESS_KEY` | Должен совпадать с паролем MinIO (или с секретом ключа S3, если используете внешний S3). Не оставлять дефолт `miniosecret`. |
| `LANGFUSE_S3_MEDIA_UPLOAD_SECRET_ACCESS_KEY` | Аналогично — свой секрет или пароль MinIO. |
| `LANGFUSE_S3_BATCH_EXPORT_SECRET_ACCESS_KEY` | Аналогично. |

**Можно оставить как в примере на PROD (не секреты или внутренние имена):**

- `POSTGRES_VERSION`, `POSTGRES_USER`, `POSTGRES_DB` — можно оставить, если устраивают имена; критичен только пароль.
- `CLICKHOUSE_USER`, `CLICKHOUSE_CLUSTER_ENABLED`, внутренние URL ClickHouse — можно не трогать при одном инстансе.
- `REDIS_HOST`, `REDIS_PORT` — внутренние имена/порты в compose.
- `MINIO_ROOT_USER` — часто оставляют `minio`; при желании можно сменить для усложнения подбора.
- Все имена бакетов и префиксы (`LANGFUSE_S3_*_BUCKET`, `*_PREFIX`), `*_REGION=auto`, `*_FORCE_PATH_STYLE`, внутренние `*_ENDPOINT` (внутри сети) — можно оставить, если не переходите на внешний S3.
- `TELEMETRY_ENABLED`, `LANGFUSE_ENABLE_EXPERIMENTAL_FEATURES` — по политике (можно оставить `true`/`false`).
- `LANGFUSE_INIT_*` — опционально; на PROD часто оставляют пустыми и создают орг/проект через UI.

Если на PROD используется **внешний S3** (не MinIO из compose), нужно заменить соответствующие `*_ENDPOINT`, `*_ACCESS_KEY_ID`, `*_SECRET_ACCESS_KEY`, при необходимости `*_REGION` и отключить `*_FORCE_PATH_STYLE`.

---
>>>DONE

#### DEV (локально): что менять / что не трогать

Принцип для DEV: **если значение из `.local/langfuse/.env.example` не обязательно менять — оставляйте как есть.**

**Минимальный путь (рекомендуется для локальной разработки на одной машине):**
- Скопируйте `docs/infra/dev_local/langfuse.env.example` → `.local/langfuse/.env`.
- Ничего не меняйте, если:
  - Langfuse UI открывается на этой же машине на `http://127.0.0.1:3000`.
  - Вы не публикуете порты Postgres/Redis/ClickHouse/MinIO наружу и не даёте доступ к UI посторонним.
>>>DONE

**Что в DEV меняют только при необходимости:**
- `NEXTAUTH_URL`: если UI доступен не на `http://127.0.0.1:3000` (другой порт / домен / reverse proxy).
- Любые пароли/секреты (Postgres/Redis/ClickHouse/MinIO, `NEXTAUTH_SECRET`, `SALT`, `ENCRYPTION_KEY`): **только если** ваша DEV-среда доступна по сети / на общей машине / есть риск чужого доступа. В этом случае применяйте те же требования, что и для PROD (см. секцию выше).

---

### 5) Запуск Langfuse
Из папки с compose:
```powershell
docker compose up -d
```

Проверки:
- UI: `http://127.0.0.1:3000`
- Логи (если нужно): `docker compose logs -f langfuse-web` / `langfuse-worker`

Первый старт может занять пару минут (миграции Postgres/ClickHouse).

---

### 6) Инициализация в UI и получение ключей для бэкенда
В UI:
1) создайте пользователя/организацию/проект (если не делаете авто-init через `LANGFUSE_INIT_*`)
2) в настройках проекта создайте **API credentials**
3) получите:
- **Public Key** (`pk-lf-...`)
- **Secret Key** (`sk-lf-...`)

---

### 7) Подключение из Python-бэкенда (промпты + взаимодействие)
Установите SDK:
```bash
pip install langfuse
```

Выставьте переменные окружения (для self-hosted укажите ваш URL):
```bash
LANGFUSE_PUBLIC_KEY="pk-lf-..."
LANGFUSE_SECRET_KEY="sk-lf-..."
LANGFUSE_BASE_URL="http://127.0.0.1:3000"
```
>>>DONE

#### 7.1. “Скачивать” промпты (получать по имени/лейблу/версии)
```python
from langfuse import get_client

langfuse = get_client()

# По умолчанию вернётся версия с label="production"
prompt = langfuse.get_prompt("movie-critic")
text = prompt.compile(criticlevel="expert", movie="Dune 2")

# Явно по лейблу
staging_prompt = langfuse.get_prompt("movie-critic", label="staging")
staging_text = staging_prompt.compile(criticlevel="expert", movie="Dune 2")

# Явно по версии
v1_prompt = langfuse.get_prompt("movie-critic", version=1)
v1_text = v1_prompt.compile(criticlevel="expert", movie="Dune 2")
```

Для chat-промпта:
```python
chat_prompt = langfuse.get_prompt("movie-critic-chat", type="chat")
messages = chat_prompt.compile(criticlevel="expert", movie="Dune 2")  # list[dict]
```

#### 7.2. Создание/обновление промптов программно
```python
from langfuse import get_client

langfuse = get_client()

langfuse.create_prompt(
    name="movie-critic",
    type="text",
    prompt="As a {{criticlevel}} movie critic, do you like {{movie}}?",
    labels=["production"],
)
```

---

### 8) Сетевые нюансы (важно)
- **Если Python-бэкенд запускается на хосте (не в Docker)**: `LANGFUSE_BASE_URL=http://127.0.0.1:3000`
- **Если бэкенд в Docker (другой compose/контейнер)**:
  - самый простой вариант на Docker Desktop: `LANGFUSE_BASE_URL=http://host.docker.internal:3000`
  - “правильнее” — подключить контейнер бэкенда в **ту же docker network** и ходить на `http://langfuse-web:3000` (имя сервиса из compose)

---

### 9) MinIO ↔ Langfuse S3 (tracing)

Langfuse v3 принимает OTLP-трейсы через `/api/public/otel/v1/traces`, но **сначала** складывает batch в MinIO (S3). Если пароль MinIO и S3-секреты в `.env` **разъехались**, в UI будет **0 traces**, а LLM/промпты могут работать.

**Симптомы:**
- В Langfuse UI: «you don't have any traces yet» при рабочих API keys.
- В логах `langfuse-web`: `Failed to upload JSON to S3` / `signature we calculated does not match`.

**Обязательное правило:** одно и то же значение для:
- `MINIO_ROOT_PASSWORD`
- `LANGFUSE_S3_EVENT_UPLOAD_SECRET_ACCESS_KEY`
- `LANGFUSE_S3_MEDIA_UPLOAD_SECRET_ACCESS_KEY`
- `LANGFUSE_S3_BATCH_EXPORT_SECRET_ACCESS_KEY` (если batch export включён)

`LANGFUSE_S3_*_ACCESS_KEY_ID` = `MINIO_ROOT_USER` (обычно `minio`).  
`LANGFUSE_S3_*_ENDPOINT` **внутри compose-сети** = `http://minio:9000` (не `http://localhost:9090`).

**Перед правкой `.env` на VM — backup с меткой времени (Ubuntu):**

```bash
cd /srv/metapromt/langfuse
cp .env ".env.backup.$(date +%Y%m%d_%H%M%S)"
ls -la .env.backup.*
```

**После выравнивания секретов — применить `.env` (на PROD: `cd /srv/metapromt/langfuse`):**

`docker compose restart` **не перечитывает** `.env`. Нужно:

```bash
docker compose up -d --force-recreate langfuse-web langfuse-worker
# при смене MINIO_ROOT_PASSWORD также: ... minio
```

Локально (`.local/langfuse/`) — то же правило после правки `.env`.

**Проверка:** снова вызвать LLM с tracing (например document call summary) и открыть **нужный проект** в UI (org-scoped `pk-lf-...` → свой Langfuse project, не чужой).

Диагностика в логах:

```bash
docker compose logs --tail=100 langfuse-web 2>&1 | grep -iE 'Failed to upload JSON to S3|signature|otel'
```

---

### 10) Обслуживание (операционка)
- **Обновление**:
  ```powershell
  docker compose pull
  docker compose up -d
  ```
- **Остановка без удаления данных**:
  ```powershell
  docker compose down
  ```
- Данные лежат в docker volumes (в compose): `langfuse_postgres_data`, `langfuse_clickhouse_data`, `langfuse_minio_data` — под бэкап ориентируйтесь в первую очередь на Postgres + ClickHouse.

---
