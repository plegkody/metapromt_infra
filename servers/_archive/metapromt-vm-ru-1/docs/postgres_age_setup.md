# PostgreSQL в Docker + Apache AGE (graph add-on) на metapromt-smartape-1-test

Ниже — практичная пошаговая инструкция, как поднять **PostgreSQL в Docker** и сразу получить **Apache AGE** (graph extension для Postgres).

Контекст по этой VM (см. `metapromt_infra: servers/_archive/metapromt-vm-ru-1/docs/nginx_and_wp.md`):
- VM: **Ubuntu 22.04**
- Nginx используется как edge reverse proxy, сервисы обычно живут на `127.0.0.1:<port>` и наружу не торчат

Поэтому по умолчанию Postgres/AGE тоже будем публиковать **только на localhost**.

---

## 0) Что именно ставим

Самый простой и надёжный путь: официальный Docker-образ **`apache/age`**.

Это **PostgreSQL + уже установленный Apache AGE** в одном контейнере.

---

## 1) Предварительные проверки на VM

```bash
uname -a
lsb_release -a || cat /etc/os-release
```

>>>
```
plegkody@metapromt-vm-ru-1:~$ uname -a
Linux metapromt-vm-ru-1 5.15.0-164-generic #174-Ubuntu SMP Fri Nov 14 20:25:16 UTC 2025 x86_64 x86_64 x86_64 GNU/Linux

plegkody@metapromt-vm-ru-1:~$ lsb_release -a || cat /etc/os-release
No LSB modules are available.
Distributor ID: Ubuntu
Description:    Ubuntu 22.04.5 LTS
Release:        22.04
Codename:       jammy
```

---

## 2) Установка Docker Engine + compose plugin (Ubuntu 22.04)

Источник: официальная схема установки Docker через репозиторий.

```bash
sudo apt update
sudo apt -y install ca-certificates curl gnupg

sudo install -m 0755 -d /etc/apt/keyrings
curl -fsSL https://download.docker.com/linux/ubuntu/gpg | sudo gpg --dearmor -o /etc/apt/keyrings/docker.gpg
sudo chmod a+r /etc/apt/keyrings/docker.gpg

echo \
  "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.gpg] https://download.docker.com/linux/ubuntu \
  $(. /etc/os-release && echo "$VERSION_CODENAME") stable" | \
  sudo tee /etc/apt/sources.list.d/docker.list > /dev/null

sudo apt update
sudo apt -y install docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
sudo systemctl enable --now docker
```
>>> DONE

Проверка:

```bash
docker --version
docker compose version
docker ps
```
>>>DONE
plegkody@metapromt-vm-ru-1:~$ docker --version
Docker version 29.2.1, build a5c7197
plegkody@metapromt-vm-ru-1:~$ docker compose version
Docker Compose version v5.0.2
plegkody@metapromt-vm-ru-1:~$ sudo docker ps
CONTAINER ID   IMAGE     COMMAND   CREATED   STATUS    PORTS     NAMES

Опционально (чтобы запускать `docker` без `sudo`):

```bash
sudo usermod -aG docker "$USER"
newgrp docker
docker ps
```

---

## 3) Подготовка директории и переменных окружения

Рекомендуемая структура на VM:

```bash
sudo mkdir -p /srv/metapromt/postgres
sudo chown -R "$USER":"$USER" /srv/metapromt/postgres
cd /srv/metapromt/postgres
```
>>>DONE

Создайте файл `.env` (не коммитить в git):

```bash
nano .env
```

Пример содержимого:

```env
POSTGRES_USER=metapromt
POSTGRES_PASSWORD=REPLACE_WITH_STRONG_PASSWORD
POSTGRES_DB=metapromt
HOST_PORT=5455
```
>>>DONE

Сгенерировать пароль (пример):

```bash
openssl rand -base64 32
```
>>>DONE

---

## 4) docker-compose.yml (Postgres + Apache AGE)

Создайте `docker-compose.yml`:

```bash
nano docker-compose.yml
```

Содержимое:

```yaml
services:
  age:
    image: apache/age:latest
    container_name: metapromt-age
    restart: unless-stopped

    # Важно: публикуем ТОЛЬКО на localhost (как и остальные сервисы на VM).
    # Если вам нужно подключение извне — см. раздел 9.
    ports:
      - "127.0.0.1:${HOST_PORT:-5455}:5432"

    environment:
      POSTGRES_USER: "${POSTGRES_USER}"
      POSTGRES_PASSWORD: "${POSTGRES_PASSWORD}"
      POSTGRES_DB: "${POSTGRES_DB}"

    volumes:
      # Важно (PostgreSQL 18+): данные лежат в /var/lib/postgresql/<major>/data.
      # Поэтому монтируем /var/lib/postgresql (а не /var/lib/postgresql/data),
      # иначе в логах будет предупреждение/ошибка про "unused mount/volume".
      - age_data:/var/lib/postgresql

    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U ${POSTGRES_USER} -d ${POSTGRES_DB}"]
      interval: 10s
      timeout: 5s
      retries: 10

volumes:
  age_data:
```

### Важно: если вы уже обновили образ до PostgreSQL 18+ и увидели ошибку про `/var/lib/postgresql/data`

Это обычно означает, что образ был обновлён на новый major (например, 17 → 18), но данные в volume остались в формате старой версии (требуется `pg_upgrade` / dump+restore). Начиная с 18+, образы `docker-library/postgres` используют major-специфичный каталог данных (см. обсуждение: [docker-library/postgres#37](https://github.com/docker-library/postgres/issues/37) и PR: [docker-library/postgres#1259](https://github.com/docker-library/postgres/pull/1259)).

- **Если данные не нужны (чистая установка / можно пересоздать)**:

```bash
docker compose down -v
docker compose up -d
docker logs --tail=200 metapromt-age
```

Флаг `-v` удаляет volumes, созданные этим compose (имя volume в системе будет с префиксом проекта, например `postgres_age_data`). Если вы уже выполнили `docker compose down` без `-v`, найдите volume и удалите вручную: `docker volume ls`, затем `docker volume rm <имя>` (например `postgres_age_data`).

- **Если данные нужны**: нужен корректный апгрейд (через `pg_upgrade` с двумя версиями или через логический дамп/восстановление). Важно, что для 18+ volume должен быть смонтирован на `/var/lib/postgresql`, чтобы `pg_upgrade --link` не упирался в границы mount point (см. ссылки выше).
>>>DONE

Запуск:

```bash
docker compose up -d
docker ps
docker logs --tail=200 metapromt-age
```
>>>DONE

---

## 5) Подключение и проверка, что Postgres живой

### 5.1 Войти в psql внутри контейнера (самый простой способ)

```bash
# Одинарные кавычки обязательны: переменные $POSTGRES_DB и $POSTGRES_USER
# заданы только ВНУТРИ контейнера; двойные кавычки раскрыли бы их на хосте
# (где они не заданы), и psql попытался бы подключиться от имени root.
docker exec -it metapromt-age sh -c 'psql -d "$POSTGRES_DB" -U "$POSTGRES_USER"'
```

Внутри psql:

```sql
select version();
```

```
plegkody@metapromt-vm-ru-1:/srv/metapromt/postgres$ docker exec -it metapromt-age sh -c 'psql -d "$POSTGRES_DB" -U "$POSTGRES_USER"'
psql (18.1 (Debian 18.1-1.pgdg13+2))
Type "help" for help.

metapromt=# select version();
                                                      version
--------------------------------------------------------------------------------------------------------------------
 PostgreSQL 18.1 (Debian 18.1-1.pgdg13+2) on x86_64-pc-linux-gnu, compiled by gcc (Debian 14.2.0-19) 14.2.0, 64-bit
(1 row)
```

Выход:

```sql
\q
```

### 5.2 Подключаться с хоста (если установлен psql-client)

Если вам нужен `psql` на самой VM, переменные нужно предварительно загрузить из `.env`:

```bash
sudo apt -y install postgresql-client
# Загрузить переменные из .env (если ещё не в окружении)
set -a && source /srv/metapromt/postgres/.env && set +a
psql -h 127.0.0.1 -p "${HOST_PORT:-5455}" -d "$POSTGRES_DB" -U "$POSTGRES_USER"
```

---

## 6) Включение Apache AGE в базе (обязательно)

Важно: AGE — это extension, и его нужно включить в конкретной БД.

Зайдите в psql (раздел 5.1) и выполните:

```sql
CREATE EXTENSION IF NOT EXISTS age;
```
```
metapromt=# CREATE EXTENSION IF NOT EXISTS age;
NOTICE:  extension "age" already exists, skipping
CREATE EXTENSION
```

Далее для каждой новой сессии (подключения) по документации AGE нужно:

```sql
LOAD 'age';
SET search_path = ag_catalog, "$user", public;
```

### 6.1 Опционально: автоподгружать AGE при каждом подключении

Чтобы не делать `LOAD 'age'` вручную на каждое подключение, можно выставить настройку на уровне базы:

```sql
-- Замените metapromt на имя вашей базы (POSTGRES_DB из .env)
ALTER DATABASE metapromt SET session_preload_libraries = 'age';
-- Put the application schema first, then AGE catalog, then defaults.
--
-- Important: in this repository the backend typically uses `POSTGRES_SCHEMA=platform` even on a DB named `metapromt`.
-- Use the *actual* application schema your backend uses.
--
-- Use `SET search_path TO ...` (comma-separated identifiers), not one big single-quoted string.
--
-- Common case (backend uses POSTGRES_SCHEMA=platform):
ALTER DATABASE metapromt SET search_path TO platform, ag_catalog, "$user", public;
--
-- Alternative (if your backend uses schema `metapromt` instead):
-- ALTER DATABASE metapromt SET search_path TO metapromt, ag_catalog, "$user", public;
```
>>>DONE

После этого переподключитесь к БД (новые сессии применят настройки).

Проверка (после переподключения):

```sql
SHOW search_path;
SELECT current_schema();
```

Важно:
- Для `search_path` на уровне базы используйте **`ALTER DATABASE ... SET search_path TO a, b, c`**.
- Не задавайте весь список одной строкой вида `SET search_path = 'a, b, c'` — иначе можно снова получить "сломанный" `search_path` и `current_schema() = NULL`.
- Специальное имя схемы пользователя в Postgres — **`"$user"`** (в двойных кавычках, как идентификатор).

---

## 7) Быстрый smoke-test AGE (создать граф и пару вершин)

Подключитесь к psql и убедитесь, что сессия подготовлена:

```sql
LOAD 'age';
SET search_path = ag_catalog, "$user", public;
```

Создать граф:

```sql
SELECT create_graph('metapromt_graph');
```

Создать две вершины и связь:

```sql
SELECT * FROM cypher('metapromt_graph', $$
  CREATE (:Person {name: 'Alice'})
$$) AS (v agtype);

SELECT * FROM cypher('metapromt_graph', $$
  CREATE (:Person {name: 'Bob'})
$$) AS (v agtype);

SELECT * FROM cypher('metapromt_graph', $$
  MATCH (a:Person {name:'Alice'}), (b:Person {name:'Bob'})
  CREATE (a)-[:KNOWS]->(b)
  RETURN a, b
$$) AS (a agtype, b agtype);
```

Если запросы выполняются — AGE работает.

---

## 8) Подключение приложения (FastAPI/другие сервисы на этой VM)

Так как мы публикуем Postgres/AGE на localhost, строка подключения будет вида:

- host: `127.0.0.1`
- port: `${HOST_PORT}` (по умолчанию `5455`)
- db: `${POSTGRES_DB}`
- user/password: из `.env`

Если backend будет запускаться в Docker — используйте общую docker network и обращайтесь к сервису по имени `age:5432` вместо `127.0.0.1`.

---

## 9) Безопасность: что делать, если нужен доступ извне

Рекомендация: **не публиковать Postgres в интернет**. Лучше:
- подключаться через **SSH tunnel**,
- или держать доступ только внутри приватной сети/VPC.

Если всё же нужно открыть порт:
1) В `docker-compose.yml` замените публикацию порта на:

```yaml
ports:
  - "${HOST_PORT:-5455}:5432"
```

2) Ограничьте доступ firewall’ом.

Вариант A (рекомендуется): если у вас default policy “deny incoming”, то достаточно разрешить только ваш IP:

```bash
sudo ufw status verbose
sudo ufw allow from YOUR_PUBLIC_IP to any port 5455 proto tcp
sudo ufw status
```

Вариант B: если у вас default policy “allow incoming” (не рекомендуется), сначала запретите порт всем, затем разрешите только свой IP:

```bash
sudo ufw status verbose
sudo ufw deny 5455/tcp
sudo ufw allow from YOUR_PUBLIC_IP to any port 5455 proto tcp
sudo ufw status
```

---

## 10) Резервные копии (backup) и восстановление

### 10.1 Бэкап одной базы (pg_dump)

```bash
mkdir -p /srv/metapromt/backups
docker exec -t metapromt-age pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" | gzip > "/srv/metapromt/backups/${POSTGRES_DB}_$(date +%d.%m.%Y).sql.gz"
```

### 10.2 Восстановление

```bash
gunzip -c "/srv/metapromt/backups/<file>.sql.gz" | docker exec -i metapromt-age psql -U "$POSTGRES_USER" -d "$POSTGRES_DB"
```

---

## 11) Обновление контейнера

Обычное обновление образа:

```bash
cd /srv/metapromt/postgres
docker compose pull
docker compose up -d
docker image prune -f
```

Важно: при переходе между мажорными версиями PostgreSQL возможны несовместимости данных. Для “жёстких” апгрейдов используйте стратегию dump/restore (раздел 10) или штатные процедуры major upgrade.

---

## 12) Подготовка Postgres для нескольких компонентов (БД/роли/привилегии)

Идея: **каждому компоненту — своя БД и свой пользователь-владелец**, чтобы изоляция была проще и безопаснее.

1) Зайдите в psql под суперпользователем (обычно это `$POSTGRES_USER` из `.env`):

```bash
docker exec -it metapromt-age psql -d postgres -U "$POSTGRES_USER"
```

2) Создайте роли и базы под сервисы (пример — под ваш backend и под n8n; имена подставьте свои):

```sql
-- 1) Пользователь/роль приложения (владелец своей БД)
CREATE ROLE metapromt_app LOGIN PASSWORD 'REPLACE_WITH_STRONG_PASSWORD';
CREATE DATABASE metapromt_app OWNER metapromt_app;

-- 2) Второй компонент
CREATE ROLE n8n_app LOGIN PASSWORD 'REPLACE_WITH_STRONG_PASSWORD';
CREATE DATABASE n8n OWNER n8n_app;
```

3) В каждой БД включайте нужные расширения отдельно (расширения “живут” на уровне БД):

```bash
docker exec -it metapromt-age psql -d metapromt_app -U "$POSTGRES_USER"
```

```sql
-- AGE (graph)
CREATE EXTENSION IF NOT EXISTS age;

-- pgvector (векторные поля)
-- (после установки pgvector, см. раздел 13)
CREATE EXTENSION IF NOT EXISTS vector;
```

4) Рекомендация по доступу:
- компонент подключается **только** под своим пользователем (`metapromt_app`, `n8n_app`, …)
- у этого пользователя нет прав на чужие базы
- доступ к Postgres снаружи не открываем (см. раздел 9), используем localhost/туннель

---

## 13) Установка pgvector (vector extension) в этот же Postgres

### Важно про `apache/age`

Официальный образ `apache/age` даёт вам Postgres + AGE, но **`pgvector` может отсутствовать**.

Надёжная прод-стратегия: собрать **свой образ** поверх `apache/age`, добавив `pgvector`.

Ниже — два варианта. Используйте **Вариант A** (рекомендуется).

### 13.A (рекомендуется) Собрать кастомный Docker-образ: AGE + pgvector

1) В директории `/srv/metapromt/postgres` создайте `Dockerfile`:

```bash
cd /srv/metapromt/postgres
nano Dockerfile
```

Содержимое:

```dockerfile
FROM apache/age:latest

# Устанавливаем pgvector.
# Вариант через сборку из исходников — максимально совместимый путь.
RUN set -eux; \
    apt-get update; \
    apt-get install -y --no-install-recommends \
      ca-certificates \
      git \
      build-essential \
      postgresql-server-dev-18; \
    git clone --depth 1 --branch v0.8.1 https://github.com/pgvector/pgvector.git /tmp/pgvector; \
    cd /tmp/pgvector; \
    make; \
    make install; \
    rm -rf /tmp/pgvector; \
    apt-get purge -y --auto-remove git build-essential postgresql-server-dev-18; \
    rm -rf /var/lib/apt/lists/*
```

Примечания:
- `postgresql-server-dev-18` соответствует Postgres 18 (образ `apache/age` сейчас ориентирован на PG18).
- Если сборка падает из‑за версии `postgresql-server-dev-*`, внутри контейнера можно посмотреть версию командой `pg_config --version` и поставить dev‑пакет под неё.

2) Обновите `docker-compose.yml`, чтобы использовать сборку:

```yaml
services:
  age:
    build:
      context: .
    image: metapromt/age-pgvector:local
    container_name: metapromt-age
    # ... остальное без изменений ...
```

3) Пересоберите и перезапустите:

```bash
cd /srv/metapromt/postgres
docker compose down
docker compose build --no-cache
docker compose up -d
docker logs --tail=200 metapromt-age
```

4) Проверьте, что расширение доступно:

```bash
docker exec -it metapromt-age psql -d "$POSTGRES_DB" -U "$POSTGRES_USER"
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

### 13.B (если повезёт с пакетами) Установить pgvector через apt-пакет

Иногда можно поставить `pgvector` как пакет `postgresql-18-pgvector` (или под другую версию Postgres).
Это быстрее, но зависит от того, какие репозитории подключены внутри образа.

Пример проверки/установки “вручную” в контейнере (не лучшая практика, но подходит для быстрой проверки):

```bash
docker exec -it metapromt-age bash
apt-get update
apt-get install -y postgresql-18-pgvector
exit
docker restart metapromt-age
```

После этого включайте расширение в БД:

```sql
CREATE EXTENSION IF NOT EXISTS vector;
```

---

## 14) Шаблон: включить AGE + pgvector в новой БД

Для любой новой БД (например `metapromt_app`):

```sql
CREATE EXTENSION IF NOT EXISTS age;
CREATE EXTENSION IF NOT EXISTS vector;

-- AGE per-session (если не делали session_preload_libraries, см. 6.1)
LOAD 'age';
SET search_path = ag_catalog, "$user", public;
```

