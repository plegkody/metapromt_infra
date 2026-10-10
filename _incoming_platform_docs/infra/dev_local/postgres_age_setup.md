# PostgreSQL в Docker Desktop + Apache AGE (Windows 11 / локальная разработка)

Ниже — практичная пошаговая инструкция для **локальной среды разработки на Windows 11**: поднять **PostgreSQL в Docker Desktop** и сразу получить **Apache AGE** (graph extension для Postgres).

Базовая идея:
- запускаем Postgres+AGE **в Docker**;
- публикуем порт **только на `127.0.0.1`** (чтобы БД не торчала в сеть);
- подключаемся к БД либо через `docker exec ... psql`, либо из приложения через строку подключения.

---

## 0) Что именно ставим

Самый простой путь: официальный Docker-образ **`apache/age`**.

Это **PostgreSQL + уже установленный Apache AGE** в одном контейнере.

---

## 1) Предварительные проверки (Windows 11)

Проверка, что Docker Desktop установлен и `docker compose` доступен:

```powershell
docker version
docker compose version
docker ps
```

```
PS D:\DEV\platform> docker version
Client:
 Version:           29.2.0
 API version:       1.53
 Go version:        go1.25.6
 Git commit:        0b9d198
 Built:             Mon Jan 26 19:28:56 2026
 OS/Arch:           windows/amd64
 Context:           desktop-linux

Server: Docker Desktop 4.59.0 (217644)
 Engine:
  Version:          29.2.0
  API version:      1.53 (minimum version 1.44)
  Go version:       go1.25.6
  Git commit:       9c62384
  Built:            Mon Jan 26 19:26:07 2026
  OS/Arch:          linux/amd64
  Experimental:     false
 containerd:
  Version:          v2.2.1
  GitCommit:        dea7da592f5d1d2b7755e3a161be07f43fad8f75
 runc:
  Version:          1.3.4
  GitCommit:        v1.3.4-0-gd6d73eb8
 docker-init:
  Version:          0.19.0
  GitCommit:        de40ad0

PS D:\DEV\platform> docker compose version
Docker Compose version v5.0.2
PS D:\DEV\platform> docker ps
CONTAINER ID   IMAGE     COMMAND   CREATED   STATUS    PORTS     NAMES

```

Если команды не находятся:
- убедитесь, что Docker Desktop запущен;
- проверьте, что установлен компонент Docker Compose (обычно идёт вместе с Docker Desktop).

---

## 2) Подготовка рабочей папки

Выберите папку, где будут лежать конфиги и тома для локального Postgres. Рекомендация — держать рядом с проектом, но **не коммитить** `.env` с паролями.

Пример (вы можете выбрать любой другой путь):

```powershell
$workDir = "D:\DEV\platform\.local\postgres_age"
New-Item -ItemType Directory -Force -Path $workDir | Out-Null
Set-Location $workDir
```

---

## 3) Переменные окружения (`.env`)

Создайте файл `.env` в рабочей папке (не коммитить в git).

Пример содержимого:

```env
POSTGRES_USER=...
POSTGRES_PASSWORD=...
POSTGRES_DB=platform
HOST_PORT=5455
```
>>>DONE

Примечания:
- `HOST_PORT=5455` выбран, чтобы не конфликтовать с локальным Postgres на `5432` (если он уже установлен).
- пароль делайте длинным; если в пароле есть символы вроде `#`/пробелов — используйте более “простые” символы или убедитесь, что ваши инструменты корректно читают `.env`.

---

## 4) `docker-compose.yml` (Postgres + Apache AGE)

Создайте `docker-compose.yml` в этой же папке.

> **Тег образа закреплён намеренно, `latest` брать нельзя.** В `latest` уехала
> сборка PostgreSQL 18 с AGE 1.7.0, где падает любой cypher `MATCH`
> (`cache lookup failed for type 0`). Репликация в граф ловит эту ошибку
> и пишет в лог, поэтому снаружи всё выглядит рабочим, а граф пуст и тесты
> сыплются сотнями. Разбор: `docs/dev/lms_module1_architecture.md` §7.3.
> Путь с 1.7.0 на 1.8.0 обновлением расширения не лечится, нужен
> `DROP EXTENSION age CASCADE` и пересоздание графов.

Содержимое:

```yaml
services:
  age:
    image: apache/age:release_PG18_1.8.0
    container_name: platform-age
    restart: unless-stopped

    # Для dev: публикуем ТОЛЬКО на localhost.
    ports:
      - "127.0.0.1:${HOST_PORT:-5455}:5432"

    environment:
      POSTGRES_USER: "${POSTGRES_USER}"
      POSTGRES_PASSWORD: "${POSTGRES_PASSWORD}"
      POSTGRES_DB: "${POSTGRES_DB}"

    volumes:
      # В Postgres 18+ официальные Docker-образы используют major-version поддиректории.
      # Поэтому volume нужно монтировать на /var/lib/postgresql (а не на /var/lib/postgresql/data),
      # иначе контейнер может уйти в restart-loop с ошибкой про "unused mount/volume".
      - age_data:/var/lib/postgresql

    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U ${POSTGRES_USER} -d ${POSTGRES_DB}"]
      interval: 10s
      timeout: 5s
      retries: 10

volumes:
  age_data:
```
>>>DONE

---

## 5) Запуск контейнера

Из рабочей папки (где лежат `.env` и `docker-compose.yml`):

```powershell
docker compose up -d
docker ps
docker logs --tail=200 platform-age
```

Если контейнер уходит в бесконечный рестарт после изменения точки монтирования volume (или после обновления образа),
обычно проще пересоздать volume (это удалит данные в этом dev-томе):

```powershell
docker compose down -v
docker compose up -d
```
>>>DONE

---

## 6) Подключение и проверка, что Postgres живой

### 6.1 Войти в `psql` внутри контейнера (самый надёжный способ)

```powershell
docker exec -it platform-age sh -lc 'psql -d "$POSTGRES_DB" -U "$POSTGRES_USER"'
```

Внутри `psql`:

```sql
select version();
```

Выход:

```sql
\q
```
>>>DONE

### 6.2 Подключение с хоста (если у вас установлен `psql`)

Если `psql` установлен локально, строка подключения будет:

- host: `127.0.0.1`
- port: `HOST_PORT` (по умолчанию `5455`)
- db: `POSTGRES_DB`
- user/password: из `.env`

Пример:

```powershell
psql -h 127.0.0.1 -p 5455 -d platform -U plegkody
```

---

## 7) Включение Apache AGE в базе (обязательно)

AGE — это extension, и его нужно включить в конкретной БД.

Зайдите в `psql` (раздел 6.1) и выполните:

```sql
CREATE EXTENSION IF NOT EXISTS age;
```
>>>DONE

Далее по документации AGE для каждой новой сессии нужно:

```sql
LOAD 'age';
SET search_path = ag_catalog, "$user", public;
```

### 7.1 Опционально: автоподгружать AGE при каждом подключении (рекомендуется для dev)

Чтобы не делать `LOAD 'age'` вручную на каждое подключение, можно выставить настройки на уровне базы:

```sql
ALTER DATABASE platform SET session_preload_libraries = 'age';
-- Put the application schema first, then AGE catalog, then defaults.
-- For this project in local dev, the app schema is typically `platform` (see `POSTGRES_SCHEMA`).
-- Use `SET search_path TO ...` (comma-separated identifiers), not one big single-quoted string.
ALTER DATABASE platform SET search_path TO platform, ag_catalog, "$user", public;
```

Примечание: первое `platform` в команде выше — это **имя базы** (`POSTGRES_DB`). Второе `platform` в списке — это **имя схемы** приложения. Если вы используете другое имя БД, замените только `ALTER DATABASE <db>`; если схема приложения другая — замените первый элемент в `TO ...`.

Проверка (после переподключения):

```sql
SHOW search_path;
SELECT current_schema();
```

Важно:
- Для `search_path` на уровне базы используйте **`ALTER DATABASE ... SET search_path TO a, b, c`**.
- Не задавайте весь список одной строкой вида `SET search_path = 'a, b, c'` — в некоторых случаях значение сохраняется так, что `SHOW search_path` показывает один "кавычечный комок", а `current_schema()` становится `NULL`.
- Специальное имя схемы пользователя в Postgres — **`"$user"`** (в двойных кавычках, как идентификатор).

---

## 8) Быстрый smoke-test AGE (создать граф и пару вершин)

Подключитесь к `psql` и убедитесь, что сессия подготовлена (если не делали настройки из 7.1):

```sql
LOAD 'age';
SET search_path = ag_catalog, "$user", public;
```

Создать граф:

```sql
SELECT create_graph('platform_graph');
```

Создать две вершины и связь:

```sql
SELECT * FROM cypher('platform_graph', $$
  CREATE (:Person {name: 'Alice'})
$$) AS (v agtype);

SELECT * FROM cypher('platform_graph', $$
  CREATE (:Person {name: 'Bob'})
$$) AS (v agtype);

SELECT * FROM cypher('platform_graph', $$
  MATCH (a:Person {name:'Alice'}), (b:Person {name:'Bob'})
  CREATE (a)-[:KNOWS]->(b)
  RETURN a, b
$$) AS (a agtype, b agtype);
```

Если запросы выполняются — AGE работает.
>>>DONE

---

## 9) Подключение приложения (backend / сервисы)

Так как мы публикуем Postgres/AGE на localhost, строка подключения будет вида:

`postgresql://<user>:<password>@127.0.0.1:<HOST_PORT>/<POSTGRES_DB>`

Пример (под ваш `.env` из раздела 3):

`POSTGRES_CONNECTION_STRING="postgresql://plegkody:...@localhost:5455/platform"`

Если backend хранит строку подключения в `be/.env` (см. переменную `POSTGRES_CONNECTION_STRING`), то используйте именно её и меняйте только host/port/db/user/password под ваши значения.

Если backend будет запускаться в Docker и жить в той же docker network, можно подключаться к Postgres по имени сервиса `age:5432` вместо `127.0.0.1`.

---
>>>DONE

## 10) Резервные копии (backup) и восстановление (кроссплатформенно для Windows)

Ниже — способ без `gzip` на хосте: делаем dump внутри контейнера и копируем файл на Windows через `docker cp`.

### 10.1 Бэкап одной базы (`pg_dump`)

```powershell
$date = Get-Date -Format "dd.MM.yyyy"
$backupDir = "D:\DEV\platform\.local\backups\postgres"
New-Item -ItemType Directory -Force -Path $backupDir | Out-Null

$dumpOnHost = Join-Path $backupDir "postgres_$date.dump"

docker exec -t platform-age sh -lc 'pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" -Fc -f /tmp/backup.dump'
docker cp "platform-age:/tmp/backup.dump" $dumpOnHost
docker exec -t platform-age rm -f /tmp/backup.dump
```

### 10.2 Восстановление (`pg_restore`)

Пример восстановления в существующую базу (ВНИМАНИЕ: перезапишет данные в целевой базе при использовании `--clean`):

```powershell
$date = Get-Date -Format "dd.MM.yyyy"
$backupDir = "D:\DEV\platform\.local\backups\postgres"
$dumpOnHost = Join-Path $backupDir "postgres_$date.dump"

docker cp $dumpOnHost "platform-age:/tmp/restore.dump"
docker exec -t platform-age sh -lc 'pg_restore -U "$POSTGRES_USER" -d "$POSTGRES_DB" --clean --if-exists /tmp/restore.dump'
docker exec -t platform-age rm -f /tmp/restore.dump
```

---

## 11) Обновление контейнера

Обычное обновление образа:

```powershell
docker compose pull
docker compose up -d
docker image prune -f
```

`pull` тянет тот тег, что записан в `docker-compose.yml`. Если там окажется
`latest`, обновление молча поменяет версию AGE и сломает граф (см. врезку
в разделе 4). Тег менять осознанно и после обновления проверять версию:

```powershell
docker exec platform-age psql -U postgres -d platform -tAc "select extversion from pg_extension where extname='age';"
```

Важно: при переходе между мажорными версиями PostgreSQL возможны несовместимости данных. Для “жёстких” апгрейдов используйте dump/restore (раздел 10) или штатные процедуры major upgrade.

---

## 12) Подготовка Postgres для нескольких компонентов (БД/роли/привилегии)

Идея: **каждому компоненту — своя БД и свой пользователь-владелец**, чтобы изоляция была проще и безопаснее.

1) Зайдите в `psql` под суперпользователем (обычно это `POSTGRES_USER` из `.env`):

```powershell
docker exec -it platform-age sh -lc 'psql -d postgres -U "$POSTGRES_USER"'
```

2) Создайте роли и базы под сервисы (пример — под backend и под второй компонент; имена подставьте свои):

```sql
CREATE ROLE platform_app LOGIN PASSWORD 'REPLACE_WITH_STRONG_PASSWORD';
CREATE DATABASE platform_app OWNER platform_app;

CREATE ROLE n8n_app LOGIN PASSWORD 'REPLACE_WITH_STRONG_PASSWORD';
CREATE DATABASE n8n OWNER n8n_app;
```

3) В каждой БД включайте расширения отдельно (расширения “живут” на уровне БД):

```powershell
docker exec -it platform-age sh -lc 'psql -d platform_app -U "$POSTGRES_USER"'
```

```sql
CREATE EXTENSION IF NOT EXISTS age;
```

Если используете `pgvector` (см. раздел 13), то:

```sql
CREATE EXTENSION IF NOT EXISTS vector;
```

---

## 13) Установка `pgvector` (ОБЯЗАТЕЛЬНО)

Официальный образ `apache/age` даёт вам Postgres + AGE, но **`pgvector` отсутствует**. Он обязателен для семантического поиска и eval-алгоритмов.

Для локальной разработки надёжный путь — собрать **свой образ** поверх `apache/age`, добавив `pgvector` из исходников.

### 13.1 Собрать кастомный Docker-образ: AGE + pgvector

1) В рабочей папке (где `docker-compose.yml`) создайте `Dockerfile`:

```dockerfile
FROM apache/age:latest

# Добавляем pgvector через сборку из исходников.
# Важно: внутри образа должен быть установлен пакет(ы), дающий pg_config и headers для текущего Postgres.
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

2) Обновите `docker-compose.yml`, чтобы использовать сборку:

```yaml
services:
  age:
    build:
      context: .
    image: platform/age-pgvector:local
    container_name: platform-age
    # ... остальное без изменений ...
```

3) Пересоберите и перезапустите:

```powershell
docker compose down
docker compose build --no-cache
docker compose up -d
docker logs --tail=200 platform-age
```

4) Проверьте, что расширение доступно:

```powershell
docker exec -it platform-age sh -lc 'psql -d "$POSTGRES_DB" -U "$POSTGRES_USER"'
```

```sql
SELECT name, default_version
FROM pg_available_extensions
WHERE name IN ('age', 'vector')
ORDER BY name;
```

5) Включите `pgvector` в нужной БД (в каждой отдельно):

```sql
CREATE EXTENSION IF NOT EXISTS vector;
```

---

## 14) Шаблон: включить AGE + pgvector в новой БД

Для любой новой БД (например `platform_app`):

```sql
CREATE EXTENSION IF NOT EXISTS age;
CREATE EXTENSION IF NOT EXISTS vector;

-- AGE per-session (если не делали session_preload_libraries, см. 7.1)
LOAD 'age';
SET search_path = ag_catalog, "$user", public;
```

