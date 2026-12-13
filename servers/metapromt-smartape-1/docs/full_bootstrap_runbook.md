> **Адаптированная копия под сервер `smartape-1` (metapromt.ru).**
> Источник: `metapromt_infra: servers/_archive/metapromt-vm-ru-1/docs/full_bootstrap_runbook.md` (проект platform).
> Дата адаптации: 10.10.2026.
>
> Автозамены в тексте ниже: `metapromt-vm-ru-1`→`metapromt.ru`, `84.252.143.236`→`91.219.151.244`,
> `Ubuntu 22.04`→`Ubuntu 26.04`, `metapromt.com`→`metapromt.ru` (кроме `*.test-blog.metapromt.com`).
> Не менялось намеренно: `*.test-blog.metapromt.com` (WordPress остаётся на `.com`) и пути к докам
> `metapromt_infra: servers/_archive/metapromt-vm-ru-1/docs/...` (ссылки на исходный репозиторий).
>
> Проверить при прохождении:
> - admin-panel (`admin.*`, Streamlit) и WordPress — не используются: соответствующие шаги исключены;
> - это Ubuntu 26.04, а не 22.04 — сверить имена/версии пакетов (postgres, node, nginx);
> - SSH: `ssh smartape-1` (алиас из `~/.ssh/config`) или `plegkody@metapromt.ru` после настройки DNS;
> - до появления DNS-записей `metapromt.ru` публичные проверки nginx/certbot невозможны.

---

## Статус прохождения (smartape-1; контуры prod + test)

> Обновляется агентом **параллельно с выполнением**. Локальная задача: `loc:76629551`.
> Обозначения: `[ ]` — не начато, `[~]` — в работе, `[x]` — выполнено. В теле шага — маркер
> `>>>DONE <дата>` под выполненным блоком (конвенция исходного runbook).

| # | Шаг | prod | test |
|---|---|---|---|
| 0 | Подключение к VM и диагностика | [x] 10.10.2026 | — |
| 1 | Базовые пакеты ОС | [x] 10.10.2026 | — |
| 2 | Nginx + Certbot | [x] 10.10.2026 | [x] 10.10.2026 |
| 3 | WordPress — исключён | — | — |
| 4 | Docker Engine + Compose plugin | [x] 10.10.2026 | — |
| 5 | PostgreSQL + Apache AGE | [x] 10.10.2026 | [x] 10.10.2026 |
| 6 | Langfuse (self-hosted) | [x] 10.10.2026 | [x] 10.10.2026 |
| 7 | Репозитории (clone) | [x] 10.10.2026 | — |
| 8 | Backend (FastAPI) + UI + автодеплой | [x] 10.10.2026 | [x] 10.10.2026 |
| — | Nginx: проксирование `/sharing/` + `/public/` (внешние ссылки) | [x] 13.10.2026 | [x] 13.10.2026 |
| 9 | Финальные проверки / Post-Deployment (§9–§10) | [x] 10.10.2026 | [x] 10.10.2026 |
| — | n8n (**вне runbook**, отдельный шаг) | [x] 10.10.2026 | [x] 10.10.2026 |
| — | Тестовый контур (по `contours_and_ports.md`) | — | [x] 10.10.2026 |
| — | Firewall (UFW) + fail2ban (**вне runbook**, host-level) | [x] 10.10.2026 | [x] 10.10.2026 |

См. также план контуров и портов: `contours_and_ports.md`.
Firewall: политика, обоснование и трекер — `docs/security.md`; скрипт применения —
`scripts/firewall_setup.sh`.

---

# Полное развертывание `metapromt.ru` с нуля (Ubuntu 26.04) — runbook

Этот документ — **единая пошаговая инструкция** для развёртывания всей системы на VM `metapromt.ru` (Ubuntu 26.04) с учётом того, что часть компонентов **могут быть уже установлены**.

Контекст VM, карта сервисов, деплой и LLM/Langfuse: см. `/.cursor/rules/metapromt_com.mdc`.

## Базовые принципы (важно, чтобы было безопасно)

- **Nginx — edge reverse proxy**: слушает `80/443` и маршрутизирует по `server_name` (поддомены).
- **Все сервисы (FastAPI, Langfuse, Postgres/AGE и т.п.)** должны слушать **только localhost** (`127.0.0.1:<port>`) и быть доступны извне **только через Nginx**.
- **Секреты не храним в репозитории**. Все `.env` на сервере — локальные файлы.

## Принятая структура директорий на VM

- **Код/репозитории**: `/srv/metapromt/repos/<repo>/`
- **Docker-компоненты (данные + compose)**: `/srv/metapromt/<component>/`
  - Postgres+AGE: `/srv/metapromt/postgres/`
  - Langfuse: `/srv/metapromt/langfuse/`
- **Выделенное хранилище (HDD)**: `/srv/metapromt/storage/` (org-файлы, org-бэкапы, pg_dump — см. `storage_layout.md`)

## 0) Подключение к VM и первичная диагностика

На вашей машине :

```bash
ssh <USER>@91.219.151.244 
```

На VM:

```bash
hostname
uname -a
lsb_release -a || cat /etc/os-release
whoami
```

## 1) Базовые пакеты ОС (идемпотентно)

```bash
sudo apt update
sudo apt -y upgrade
sudo apt -y install curl ca-certificates gnupg git unzip rsync openssl
```

Проверка:

```bash
git --version
curl --version | head -n 1
openssl version
```
>>>DONE 10.10.2026 (smartape-1): `apt update && upgrade` (46 пакетов, установлен kernel 7.0.0-38); установлены `curl ca-certificates gnupg git unzip rsync openssl`. Проверено: git 2.53.0, curl 8.18.0, openssl 3.5.5, rsync 3.4.1, unzip 6.00.

## 2) Nginx + Certbot (обязательно) — проверить/доустановить

### 2.1 Проверки “уже установлено?”

```bash
nginx -v
systemctl status nginx --no-pager || true

certbot --version || true
```

### 2.2 Установка (если чего-то нет)

Включить автозапуск:

```bash
sudo systemctl enable --now nginx
```

Проверка:

```bash
sudo nginx -t
systemctl status nginx --no-pager
```
>>>DONE 10.10.2026 (smartape-1): установлены `nginx` 1.28.3 (Ubuntu) и `certbot` 4.0.0 + `python3-certbot-nginx` из apt. `systemctl enable --now nginx` — active; `nginx -t` — ok. Сертификаты выпускаются позже (после vhost'ов).

### 2.3 Конфиги Nginx (важное правило про `default`)

Держите `/etc/nginx/sites-available/default` **минимальным** и не “привязывайте” к нему реальные домены.
Причина: `certbot` может менять `default`, и домены начнут отдавать “Welcome to nginx”.

Референс-файл с комментарием: `metapromt_infra: servers/_archive/metapromt-vm-ru-1/docs/server_files/etc_nginx_sites_available/default`.

### 2.4 gzip (обязательно для UI)

В stock-конфиге Ubuntu `gzip on` уже стоит, но `gzip_types` закомментирован. Сжимается
только `text/html` (этот тип nginx сжимает всегда по умолчанию), а `JS`, `CSS`, `JSON`,
`SVG` уходят сырыми. На портале это ~13 МБ вместо ~2,7 МБ на первую загрузку.

Правка — в http-контексте `/etc/nginx/nginx.conf` (перед правкой сделать бэкап
`nginx.conf.bak.<ts>`):

```nginx
gzip on;
gzip_vary on;
gzip_proxied any;
gzip_comp_level 6;
gzip_min_length 1024;
# text/html сжимается всегда по умолчанию — добавлять его в gzip_types нельзя
# (nginx ругается "duplicate MIME type text/html").
gzip_types text/plain text/css text/xml text/javascript
           application/json application/javascript application/x-javascript
           application/xml application/xml+rss image/svg+xml
           application/manifest+json application/wasm font/woff font/woff2;
```

Применение: `sudo nginx -t && sudo systemctl reload nginx` (reload, не restart).

Проверка: `curl -sI -H 'Accept-Encoding: gzip' https://portal.metapromt.ru/assets/<bundle>.js`
→ в ответе должен быть `Content-Encoding: gzip`.

>>>DONE 21.10.2026 (smartape-1, prod): блок gzip в `/etc/nginx/nginx.conf` раскомментирован и расширен (`gzip_vary`, `gzip_proxied any`, `comp_level 6`, `min_length 1024`, типы: css/js/json/svg/woff/wasm и др.); бэкап `nginx.conf.bak.20261021181901`; `nginx -t` ok, `reload`. Проверено на прод-UI: `client-*.js` 192 938 → 60 479 Б, `main-*.js` 5 585 → 2 678 Б, `main-*.css` 3 438 → 656 Б, во всех ответах `Content-Encoding: gzip`. Задача **#410**.

## 3) WordPress — исключён

WordPress на этом сервере не используется (контур `*.test-blog.metapromt.com` остаётся на `.com`,
не мигрируем). Раздел с установкой PHP-FPM/MariaDB удалён как неактуальный.

## 4) Docker Engine + Docker Compose plugin (обязателен для Postgres/AGE и Langfuse)

### 3.1 Проверка “уже установлено?”

```bash
docker --version || true
docker compose version || true
systemctl status docker --no-pager || true
```

### 3.2 Установка (если Docker отсутствует)

Используйте шаги из `metapromt_infra: servers/_archive/metapromt-vm-ru-1/docs/postgres_age_setup.md` раздел “2) Установка Docker Engine + compose plugin”.

После установки (или если Docker был установлен) убедитесь, что сервис запущен:

```bash
sudo systemctl enable --now docker
sudo docker ps
```

Опционально (чтобы запускать `docker` без `sudo`):

```bash
sudo usermod -aG docker "$USER"
newgrp docker
docker ps
```
>>>DONE 10.10.2026 (smartape-1): Docker Engine 29.9.0 + Compose v5.6.0 + buildx 0.38.0 установлены из официального репо Docker (`resolute stable`); `docker.service` enabled+active; `plegkody` добавлен в группу `docker` (применится в новой сессии; сейчас работаем через `sudo docker`).

## 5) PostgreSQL + Apache AGE (graph) — проверить/поставить

Источник с детальными шагами: `metapromt_infra: servers/_archive/metapromt-vm-ru-1/docs/postgres_age_setup.md`.

### 4.1 Быстрая проверка “уже поднято?”

0) Проверим, не стоит ли “системный” Postgres (не через Docker):

```bash
psql --version || true
systemctl status postgresql --no-pager || true
```
```
plegkody@metapromt.ru:~$ psql --version || true
Command 'psql' not found, but can be installed with:
apt install postgresql-client-common
Please ask your administrator.
plegkody@metapromt.ru:~$ systemctl status postgresql --no-pager || true
Unit postgresql.service could not be found.
```

1) Есть ли контейнер:

```bash
docker ps --format "table {{.Names}}\t{{.Image}}\t{{.Status}}\t{{.Ports}}" | sed -n '1p;/metapromt-age/p'
```

```
plegkody@metapromt.ru:~$ docker ps --format "table {{.Names}}\t{{.Image}}\t{{.Status}}\t{{.Ports}}" | sed -n '1p;/metapromt-age/p'
NAMES     IMAGE     STATUS    PORTS
```

2) Если `metapromt-age` найден — проверим, что Postgres живой:

```bash
docker exec -it metapromt-age sh -lc 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -c "select version();"'
```

```
plegkody@metapromt.ru:~$ docker exec -it metapromt-age sh -lc 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -c "select version();"'
Error response from daemon: No such container: metapromt-age
```

3) Проверим, что AGE доступен и включён в БД:

```bash
docker exec -it metapromt-age sh -lc 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -c "select extname, extversion from pg_extension where extname = '\''age'\'';"'
```

Если запрос вернул строку с `age` — расширение включено.

### 4.2 Если контейнера нет — установка “с нуля”

Выполните `metapromt_infra: servers/_archive/metapromt-vm-ru-1/docs/postgres_age_setup.md` разделы:
- “3) Подготовка директории и переменных окружения”
- “4) docker-compose.yml (Postgres + Apache AGE)”
- “5) Подключение и проверка, что Postgres живой”
- “6) Включение Apache AGE в базе (обязательно)”
- “7) Быстрый smoke-test AGE”
>>>DONE 10.10.2026 (smartape-1, prod): развёрнут `/srv/metapromt/prod/postgres` (compose-проект `mp-prod`, контейнер `metapromt-age-prod`, сеть `mp-prod-net`, порт `127.0.0.1:5455`). Образ — кастомная сборка `metapromt/age-pgvector:local` поверх `apache/age:latest` (PostgreSQL 18.6) с добавленным `postgresql-18-pgvector` из PGDG. Включены расширения `age` 1.8.0 и `vector` 0.8.7; для БД `metapromt` выставлены `session_preload_libraries='age'` и `search_path = metapromt, ag_catalog, "$user", public`. Секрет `POSTGRES_PASSWORD` сгенерирован на сервере (`openssl rand -hex 24`), `.env` с правами 600. На хосте выставлен `vm.overcommit_memory=1` (Redis). Порт Postgres — только `127.0.0.1:5455`.

Ключевые требования по безопасности из той инструкции:
- порт Postgres публикуем **только на localhost** (например `127.0.0.1:5455->5432`);
- наружу Postgres **не открываем**, используем localhost или SSH tunnel.

### 4.3 (Опционально) pgvector в этом же Postgres

Если вашему backend нужен `pgvector`, используйте `metapromt_infra: servers/_archive/metapromt-vm-ru-1/docs/postgres_age_setup.md` раздел “13) Установка pgvector”.

### 4.4 Доступ к Postgres/AGE “снаружи” (pgAdmin с Windows 11)

По умолчанию (и **рекомендуется**) Postgres на VM не публикуется наружу: порт пробрасывается **только на localhost** (пример: `127.0.0.1:5455->5432`). Для внешнего доступа используйте **SSH tunnel**.

#### Вариант A (рекомендуется): SSH tunnel + pgAdmin (без открытия портов наружу)

1) Убедитесь, что Postgres слушает только `127.0.0.1` на VM:

```bash
sudo ss -lntp | sed -n '1p;/\:5455 /p;/\:5432 /p'
```

Ожидаемо: `127.0.0.1:5455` (или другой ваш localhost-порт).

2) На Windows 11 (локальный компьютер) поднимите SSH-туннель:

```powershell
ssh -N -L 5455:127.0.0.1:5455 plegkody@metapromt.ru
```
>>>done

Пока эта команда работает, на вашем ПК будет доступен `127.0.0.1:5455`, который проксируется на Postgres на VM.

3) В pgAdmin создайте подключение:
- **Host name/address**: `127.0.0.1`
- **Port**: `5455`
- **Maintenance database**: значение `POSTGRES_DB` из compose для `metapromt-age`
- **Username**: значение `POSTGRES_USER`
- **Password**: значение `POSTGRES_PASSWORD`

Примечание: pgAdmin также умеет SSH-tunnel “внутри” (SSH Host/User/Key) — можно использовать его вместо отдельной команды `ssh -L`.

#### Вариант B (не рекомендуется): открыть порт Postgres наружу

Открывать Postgres в интернет — высокий риск. Если это всё же нужно (например, временно для миграции), минимальный безопасный baseline:
- открыть порт **только** на доверенные IP (allowlist) на firewall;
- оставить парольную аутентификацию (или настроить mTLS с client cert);
- не использовать `trust`/пустые пароли.

Технически, чтобы Postgres стал доступен извне на VM, нужно:

1) В `docker-compose.yml` для `metapromt-age` заменить публикацию порта с localhost-only на публичную (пример):
- было: `127.0.0.1:5455:5432`
- стало: `5455:5432` (эквивалентно `0.0.0.0:5455:5432`)

2) Разрешить вход на порт **только** с вашего IP (пример для `ufw`, если он включён):

```bash
sudo ufw allow from <YOUR_PUBLIC_IP> to any port 5455 proto tcp
```

3) Перезапустить compose и ещё раз проверить сокеты:

```bash
cd /srv/metapromt/postgres
docker compose up -d
sudo ss -lntp | sed -n '1p;/\:5455 /p'
```

Если при попытке подключиться извне получаете `no pg_hba.conf entry` — значит политика доступа Postgres запрещает remote host-connections; нужно настраивать `pg_hba.conf`/TLS внутри контейнера (лучше вместо этого вернуться к варианту A с SSH tunnel).

#### “Public key” vs пароль: как реально аутентифицироваться

- **Через SSH tunnel**: аутентификация на VM может быть по **SSH ключу** (public key) — это нормально и рекомендуется.
- **В сам Postgres**: стандартно — **логин/пароль** (обычно SCRAM). SSH‑ключи Postgres **не понимает**.
- **Client certificate (mTLS)**: возможно, но это отдельная настройка TLS для Postgres (сертификаты, `ssl=on`, `pg_hba.conf` с `cert`/`clientcert=verify-full`). Делайте это только если вам действительно нужна “пароль‑less” схема, иначе проще и безопаснее SSH tunnel + пароль.

## 6) Langfuse (self-hosted) — поднять на VM в Docker

Источник (локальная дока, адаптируем под VM): `platform repo: metapromt_infra (infra repo) dev_local/langfuse.md`.

### 5.1 Подготовка директории

```bash
sudo mkdir -p /srv/metapromt/langfuse
sudo chown -R "$USER":"$USER" /srv/metapromt/langfuse
cd /srv/metapromt/langfuse
```
>>>DONE

### 5.2 Взять официальный `docker-compose.yml`

Вариант A (проще, нужен интернет на VM):

```bash
curl -fsSL "https://raw.githubusercontent.com/langfuse/langfuse/main/docker-compose.yml" -o docker-compose.yml
```
>>>DONE


### 5.3 Создать `.env` и задать секреты (PROD-подход)

Создайте файл:

```bash
nano .env
```

Секреты генерируйте на VM (не копируйте “примерные”):

```bash
openssl rand -base64 32   # для NEXTAUTH_SECRET (и можно для SALT)
openssl rand -hex 32      # для ENCRYPTION_KEY (64 hex-символа)
```

Минимально важные переменные, которые **обязательно** должны быть заданы сильными значениями (точный список и смысл — в `platform repo: metapromt_infra (infra repo) dev_local/langfuse.md`):
- `POSTGRES_PASSWORD`
- `NEXTAUTH_SECRET`
- `SALT`
- `ENCRYPTION_KEY` (64 hex)
- `REDIS_AUTH`
- `CLICKHOUSE_PASSWORD`
- `MINIO_ROOT_PASSWORD`
- `LANGFUSE_S3_EVENT_UPLOAD_SECRET_ACCESS_KEY` — **то же значение**, что `MINIO_ROOT_PASSWORD` (см. §5.5.1)
- `LANGFUSE_S3_MEDIA_UPLOAD_SECRET_ACCESS_KEY` — **то же значение**, что `MINIO_ROOT_PASSWORD`
- `LANGFUSE_S3_BATCH_EXPORT_SECRET_ACCESS_KEY` — то же, если batch export включён
- `NEXTAUTH_URL`

Шаблон с привязкой плейсхолдеров: `metapromt_infra: servers/_archive/metapromt-vm-ru-1/docs/server_files/srv/metapromt/langfuse/.env.example`.

Рекомендуемое значение `NEXTAUTH_URL`, если Langfuse будет за Nginx:
- `NEXTAUTH_URL=https://langfuse.metapromt.ru`

Если вы пока не публикуете Langfuse наружу, оставляйте:
- `NEXTAUTH_URL=http://127.0.0.1:3000`
>>>DONE

### 5.4 Зафиксировать “localhost-only” для портов в compose

Проверьте ваш `docker-compose.yml`: все `ports:` которые публикуются наружу, должны быть прибинжены к `127.0.0.1`.

Минимально:
- UI Langfuse: `127.0.0.1:3000:3000`
- MinIO (если он публикуется): тоже **только** на `127.0.0.1` (UI/console MinIO не должен торчать наружу).

После запуска дополнительно проверим сокеты командой:

```bash
sudo ss -lntp | sed -n '1p;/\:3000 /p;/\:9090 /p;/\:9000 /p'
```

### 5.4.1 Redis: включить `vm.overcommit_memory` на хосте VM (рекомендуется)

Контейнер **Redis** из стека Langfuse при старте может писать предупреждение:

`WARNING Memory overcommit must be enabled!`

Это настройка **Linux на хосте** (не внутри контейнера). Без неё фоновое сохранение RDB и репликация Redis теоретически могут падать при нехватке памяти или в редких краевых случаях.

**Сразу (до перезагрузки):**

```bash
sudo sysctl vm.overcommit_memory=1
```

**Закрепить после перезагрузки** — отдельный drop-in под `sysctl.d` (удобно смотреть и откатывать):

```bash
echo 'vm.overcommit_memory = 1' | sudo tee /etc/sysctl.d/99-redis-overcommit.conf
sudo sysctl --system
```

Проверка:

```bash
sysctl vm.overcommit_memory
# ожидаемо: vm.overcommit_memory = 1
```

После этого перезапускать стек Langfuse не обязательно; предупреждение в логах Redis может остаться до следующего рестарта контейнера `redis`.

### 5.5 Запуск Langfuse

```bash
cd /srv/metapromt/langfuse
docker compose up -d
docker compose ps
docker compose logs --tail=200 langfuse-web
```

Первый старт может занять несколько минут (миграции). Все сервисы должны быть в состоянии **Up** (и при наличии healthcheck — **healthy**). Если **langfuse-web** показывает **Restarting (1)** — контейнер падает при старте.

**Если langfuse-web в цикле перезапусков:**

1. Посмотреть последние логи:
   ```bash
   docker compose logs --tail=200 langfuse-web
   ```
>>>DONE

4. Частая причина падений — неверный S3 endpoint: в `.env` должно быть `LANGFUSE_S3_MEDIA_UPLOAD_ENDPOINT=http://minio:9000` (не `http://localhost:9090`).
5. Проверить остальные обязательные переменные: `NEXTAUTH_SECRET`, `SALT`, `ENCRYPTION_KEY`, пароли для Redis, ClickHouse, MinIO — все должны быть заданы и совпадать с настройками соответствующих сервисов.

### 5.5.1 MinIO ↔ Langfuse S3 (tracing ingest)

Без корректного S3 **трейсы не появятся в UI** (0 traces), хотя API keys и промпты могут работать. Langfuse v3 кладёт OTLP batch в MinIO (S3); при неверном секрете ingest отвечает **500**, в ClickHouse остаётся **0** строк в `traces`.

**Симптомы:**

- UI: «you don't have any traces yet» при рабочих `pk-lf-...` / `sk-lf-...`.
- Логи `langfuse-web`: `Failed to upload JSON to S3`, `signature we calculated does not match`.
- Python SDK (backend): `Internal Server Error` / `Failed to export span batch` при `flush()`.

**Правило для `/srv/metapromt/langfuse/.env`:** одно и то же значение для:

- `MINIO_ROOT_PASSWORD`
- `LANGFUSE_S3_EVENT_UPLOAD_SECRET_ACCESS_KEY`
- `LANGFUSE_S3_MEDIA_UPLOAD_SECRET_ACCESS_KEY`
- `LANGFUSE_S3_BATCH_EXPORT_SECRET_ACCESS_KEY` (если `LANGFUSE_S3_BATCH_EXPORT_ENABLED=true`)

`LANGFUSE_S3_*_ACCESS_KEY_ID` = `MINIO_ROOT_USER` (обычно `minio`).  
`LANGFUSE_S3_*_ENDPOINT` **внутри compose-сети** = `http://minio:9000` (не `http://localhost:9090`).

**Важно про MinIO volume:** `MINIO_ROOT_PASSWORD` в `.env` применяется при **первом** создании volume. Если volume уже существует, смена пароля только в `.env` не меняет учётку в данных MinIO — тогда либо выровнять все `LANGFUSE_S3_*_SECRET_*` под **фактический** пароль MinIO (`mc alias set` / `mc admin user`), либо (разрушительно) пересоздать volume `langfuse_minio_data`.

**Какой проект смотреть в UI:** org-scoped API key из portal → **свой** Langfuse project (`pk-lf-...` в таблице `api_keys`), не обязательно проект `MetaPromt` из `LANGFUSE_INIT_*`. Организация «MetaPromt» в Langfuse UI ≠ portal org.

**Backup `.env` перед правкой (Ubuntu):**

```bash
cd /srv/metapromt/langfuse
cp .env ".env.backup.$(date +%Y%m%d_%H%M%S)"
ls -la .env.backup.*
```

**Применить изменения `.env` (обязательно recreate, не только restart):**

`docker compose restart` **не перечитывает** `.env` — контейнеры сохраняют старые `LANGFUSE_S3_*` в environment. После правки секретов на PROD используйте:

```bash
cd /srv/metapromt/langfuse
docker compose up -d --force-recreate langfuse-web langfuse-worker
# если меняли MINIO_ROOT_PASSWORD / MINIO_ROOT_USER:
# docker compose up -d --force-recreate minio langfuse-web langfuse-worker
```

`docker compose restart` — только когда `.env` **не** менялся (например, временный сбой сети).

**Проверка, что контейнер подхватил `.env`:**

```bash
cd /srv/metapromt/langfuse
set -a && source .env && set +a

# длины секретов в файле (должны совпадать между собой)
for v in MINIO_ROOT_PASSWORD LANGFUSE_S3_EVENT_UPLOAD_SECRET_ACCESS_KEY; do
  val=$(grep "^${v}=" .env | cut -d= -f2- | tr -d '\r"')
  echo "$v length=${#val}"
done

# секрет внутри langfuse-web должен совпасть с .env (yes)
docker compose exec -T langfuse-web sh -c \
  'test "$LANGFUSE_S3_EVENT_UPLOAD_SECRET_ACCESS_KEY" = "'"$LANGFUSE_S3_EVENT_UPLOAD_SECRET_ACCESS_KEY"'" \
  && echo EVENT_SECRET_MATCH=yes || echo EVENT_SECRET_MATCH=no'
```

Ожидаемо: `EVENT_SECRET_MATCH=yes`. Если `no` — сделайте `--force-recreate` (см. выше).

**Проверка MinIO credentials (сеть compose, с хоста):**

```bash
cd /srv/metapromt/langfuse
set -a && source .env && set +a
docker run --rm --network langfuse_default minio/mc:latest \
  alias set test http://minio:9000 "$MINIO_ROOT_USER" "$MINIO_ROOT_PASSWORD"
# ожидаемо: Added `test` successfully.
```

**Проверка traces после фикса:**

```bash
docker exec langfuse-clickhouse-1 clickhouse-client -q 'SELECT count() FROM traces'
```

Затем **новый** LLM-вызов с tracing (старые суммаризации/чаты **не** появятся задним числом). В UI — Tracing в проекте, соответствующем `pk-lf-...` org.

Диагностика логов:

```bash
docker compose logs --tail=100 langfuse-web 2>&1 | grep -iE 'Failed to upload JSON to S3|signature|otel'
```

Подробнее: `platform repo: metapromt_infra (infra repo) dev_local/langfuse.md` § «MinIO ↔ Langfuse S3».

### 5.6 Публикация Langfuse через Nginx (рекомендуется)

1) DNS: `langfuse.metapromt.ru` → `91.219.151.244`.
2) Nginx site:

```bash
sudo nano /etc/nginx/sites-available/langfuse.metapromt.ru
```

```nginx
server {
    listen 80;
    server_name langfuse.metapromt.ru;

    access_log /var/log/nginx/langfuse.access.log;
    error_log  /var/log/nginx/langfuse.error.log;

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

Включить сайт и перезагрузить Nginx:

```bash
sudo ln -s /etc/nginx/sites-available/langfuse.metapromt.ru /etc/nginx/sites-enabled/
sudo nginx -t
sudo systemctl reload nginx
```
>>>DONE

3) Выпустить сертификат:

```bash
sudo certbot --nginx -d langfuse.metapromt.ru
```
>>>DONE

4) Проверить сертификаты:

```bash
sudo certbot certificates
sudo certbot renew --dry-run
```

```
plegkody@metapromt.ru:/srv/metapromt/langfuse$ sudo certbot certificates
Saving debug log to /var/log/letsencrypt/letsencrypt.log

- - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - -
Found the following certs:
  Certificate Name: langfuse.metapromt.ru
    Serial Number: 61a022f77e10c0e6373c893b3d1fdcc2be4
    Key Type: RSA
    Domains: langfuse.metapromt.ru
    Expiry Date: 2026-06-02 07:22:23+00:00 (VALID: 89 days)
    Certificate Path: /etc/letsencrypt/live/langfuse.metapromt.ru/fullchain.pem
    Private Key Path: /etc/letsencrypt/live/langfuse.metapromt.ru/privkey.pem
  Certificate Name: metapromt.ru
    Serial Number: 65054fa6992db7200991d29e5059d674412
    Key Type: RSA
    Domains: metapromt.ru n8n.metapromt.ru portal.metapromt.ru
    Expiry Date: 2026-04-19 05:04:22+00:00 (VALID: 45 days)
    Certificate Path: /etc/letsencrypt/live/metapromt.ru/fullchain.pem
    Private Key Path: /etc/letsencrypt/live/metapromt.ru/privkey.pem
  Certificate Name: rocketwork.test-blog.metapromt.com
    Serial Number: 67744b3be4328344a49bc43021f8c58081a
    Key Type: RSA
    Domains: rocketwork.test-blog.metapromt.com
    Expiry Date: 2026-04-19 05:17:55+00:00 (VALID: 45 days)
    Certificate Path: /etc/letsencrypt/live/rocketwork.test-blog.metapromt.com/fullchain.pem
    Private Key Path: /etc/letsencrypt/live/rocketwork.test-blog.metapromt.com/privkey.pem
```

#### 5.6.1 Дополнительный поддомен для тестового окружения: `langfuse.test.metapromt.ru`

Этот поддомен обычно используют как **staging-алиас** на тот же Langfuse за тем же upstream (`127.0.0.1:3000`).

Важно: Langfuse использует `NEXTAUTH_URL` (callback/redirect). Если вы планируете логиниться именно через `langfuse.test.metapromt.ru`, то **каноническим** URL должен стать этот домен, иначе возможны проблемы с callback.

- Если `langfuse.test.metapromt.ru` будет *основным* публичным URL для Langfuse:
  - выставьте `NEXTAUTH_URL=https://langfuse.test.metapromt.ru` в `/srv/metapromt/langfuse/.env`
  - примените: `cd /srv/metapromt/langfuse && docker compose up -d`
- Если `langfuse.test.metapromt.ru` нужен только как алиас (а основной URL остаётся `langfuse.metapromt.ru`) — оставляйте `NEXTAUTH_URL` как есть, но учитывайте, что аутентификация/редиректы могут “возвращать” на основной домен.

Шаги по инфраструктуре такие же:

1) DNS: `langfuse.test.metapromt.ru` → `91.219.151.244`.
2) Nginx site:

```bash
sudo nano /etc/nginx/sites-available/langfuse.test.metapromt.ru
```

```nginx
server {
    listen 80;
    server_name langfuse.test.metapromt.ru;

    access_log /var/log/nginx/langfuse.test.access.log;
    error_log  /var/log/nginx/langfuse.test.error.log;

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

Включить сайт и перезагрузить Nginx:

```bash
sudo ln -s /etc/nginx/sites-available/langfuse.test.metapromt.ru /etc/nginx/sites-enabled/
sudo nginx -t
sudo systemctl reload nginx
```

3) Выпустить сертификат:

```bash
sudo certbot --nginx -d langfuse.test.metapromt.ru
```

4) Проверить сертификаты:

```bash
sudo certbot certificates
sudo certbot renew --dry-run
```

### 5.7 Ключи Langfuse для backend

В UI Langfuse:
- создайте org/project;
- создайте **API credentials** и получите `LANGFUSE_PUBLIC_KEY` и `LANGFUSE_SECRET_KEY`.

Backend будет ожидать:
- `LANGFUSE_PUBLIC_KEY`
- `LANGFUSE_SECRET_KEY`
- `LANGFUSE_BASE_URL` (например `https://langfuse.metapromt.ru` или `http://127.0.0.1:3000`, в зависимости от схемы доступа)

>>>DONE 10.10.2026 (smartape-1, prod): Langfuse v3 self-hosted развёрнут в `/srv/metapromt/prod/langfuse` (compose-проект `mp-prod-langfuse`). Порты только на `127.0.0.1`: web 3000, worker 3030, clickhouse 8123/9000, minio 9010 (S3 API) / 9020 (console), postgres 5432, redis 6379. Секреты сгенерированы на сервере, `.env` 600; S3-секреты == `MINIO_ROOT_PASSWORD` (`EVENT_SECRET_MATCH=yes`), bucket `langfuse` создан автоматически. Org/project/user и API-ключи (`pk-lf-...`/`sk-lf-...`) созданы через `LANGFUSE_INIT_*` (org/project `MetaPromt`, админ `admin@metapromt.ru`). Отличие от источника: образ `cgr.dev/chainguard/minio` теперь требует авторизации (403), `minio/minio` удалён из Docker Hub → используется `bitnamilegacy/minio:latest` (`MINIO_DEFAULT_BUCKETS=langfuse`, healthcheck через `curl .../minio/health/live`). Nginx-vhost `langfuse.metapromt.ru` → `127.0.0.1:3000`, TLS Let's Encrypt выпущен (ECDSA, до 08.01.2027), http→https 301. Внешняя проверка: `https://langfuse.metapromt.ru/api/public/health` → 200.

## 7) Клонирование ваших репозиториев на VM

Для metapromt_platform (текущий репозиторий):
- remote: `https://github.com/plegkody/metapromt_platform.git`

Подготовка директории:

```bash
sudo mkdir -p /srv/metapromt/repos
sudo chown -R "$USER":"$USER" /srv/metapromt
```

### 7.0 Доступ к приватным репозиториям GitHub (SSH-ключ на VM)

Если репозиторий приватный, то команда вида:

```bash
git clone https://github.com/plegkody/metapromt_platform.git
```

будет запрашивать авторизацию (GitHub больше не принимает пароль по HTTPS; нужен PAT или SSH).
Рекомендуемый вариант для VM — **клонировать по SSH** и хранить **приватный ключ** только на сервере.

#### 7.0.1 Подготовить SSH на VM (для обоих вариантов)

```bash
sudo apt update
sudo apt -y install openssh-client

mkdir -p ~/.ssh
chmod 700 ~/.ssh
```

##### Вариант 0 (рекомендуется для серверов): Deploy key (read-only) — автономный git pull

Сервер должен уметь `git pull` **сам**, без живого оператора и ssh-агента. Agent forwarding
(Вариант A ниже) хрупок — ломается в cron/CI, при работе другого человека или после перезапуска
агента — и менее безопасен (проброшенный агент даёт доступ к остальным ресурсам GitHub-аккаунта).
Deploy key же привязан к **одному** репозиторию и только на **чтение**.

На сервере заведите **свой ключ для каждого контура**. На `smartape-1` контуры живут на одном
хосте, поэтому ключа два — для прод- и тест-чекаута:

```bash
# prod-чекаут
ssh-keygen -t ed25519 -N '' -C "metapromt-deploy-prod@$(hostname)" -f ~/.ssh/metapromt_deploy_prod
# test-чекаут
ssh-keygen -t ed25519 -N '' -C "metapromt-deploy-test@$(hostname)" -f ~/.ssh/metapromt_deploy_test

# публичные части — добавить в GitHub (см. ниже)
cat ~/.ssh/metapromt_deploy_prod.pub
cat ~/.ssh/metapromt_deploy_test.pub
```

Добавьте публичные ключи в GitHub как **Deploy keys** репозитория
(`Settings → Deploy keys → Add deploy key`), **не** включая «Allow write access» (нужно только
чтение). Каждый ключ добавляется **отдельно** — у репозитория может быть несколько deploy keys.

Привяжите ключ к чекауту **per-checkout** (безопаснее глобального `~/.ssh/config`):

```bash
git -C /srv/metapromt/repos/<repo>      config core.sshCommand "ssh -i ~/.ssh/metapromt_deploy_prod"
git -C /srv/metapromt/repos/<repo>_test config core.sshCommand "ssh -i ~/.ssh/metapromt_deploy_test"
```

Проверка (после добавления ключей в GitHub):

```bash
ssh -i ~/.ssh/metapromt_deploy_prod -o IdentitiesOnly=yes -T git@github.com
# ожидаемо: Hi <аккаунт>! You've successfully authenticated, but GitHub does not provide shell access.
```

> **Переход без простоя.** Форма `core.sshCommand "ssh -i <key>"` **без** `IdentitiesOnly`
> сохраняет fallback на ssh-агент (если он проброшен), поэтому до добавления ключа в GitHub
> текущий `git pull` не ломается — он продолжает работать через агент, а после добавления ключа
> начинает работать автономно.

##### Вариант A (временный): agent forwarding — без копирования приватного ключа на VM

> Не рекомендуется как постоянная схема (см. Вариант 0): зависит от живого оператора и его агента,
> не работает для автодеплоя. Оставлен как быстрый временный способ до настройки deploy key.

На локальном компьютере убедитесь, что ключ загружен в ssh-agent.

**Локальный компьютер — Windows 11:** если `ssh-add -l` выдаёт *Error connecting to agent: No such file or directory*, значит служба OpenSSH Authentication Agent не запущена. Запустите её (PowerShell от имени администратора):

```powershell
Get-Service ssh-agent | Set-Service -StartupType Manual
Start-Service ssh-agent
```

После этого в обычном CMD или PowerShell:

```powershell
ssh-add -l
# если ключа нет в списке — добавьте (путь к ключу на Windows):
ssh-add C:\Users\plegk\.ssh\plegkody2
# или, если ключ RSA: ssh-add $env:USERPROFILE\.ssh\id_rsa
```

```
C:\Users\plegk>ssh-add C:\Users\plegk\.ssh\plegkody2
Enter passphrase for C:\Users\plegk\.ssh\plegkody2:
Identity added: C:\Users\plegk\.ssh\plegkody2 (plegkody@codoproject.ru)
```

**Локальный компьютер — Linux/macOS:**

```bash
ssh-add -l
# если ключа нет в списке — добавьте:
ssh-add ~/.ssh/id_ed25519
```

Подключайтесь к VM с включённым forwarding:

```bash
ssh -A plegkody@metapromt.ru
```

На VM проверьте, что агент проброшен, и что GitHub аутентифицируется вашим ключом:

```bash
echo "$SSH_AUTH_SOCK"
ssh -T git@github.com
```

```
plegkody@metapromt.ru:~$ echo "$SSH_AUTH_SOCK"
/tmp/ssh-XXXXH2bQ7j/agent.735733
plegkody@metapromt.ru:~$ ssh -T git@github.com
The authenticity of host 'github.com (140.82.121.3)' can't be established.
ED25519 key fingerprint is SHA256:+DiY3wvvV6TuJJhbpZisF/zLDA0zPMSvHdkr4UvCOqU.
This key is not known by any other names
Are you sure you want to continue connecting (yes/no/[fingerprint])? yes
Warning: Permanently added 'github.com' (ED25519) to the list of known hosts.
Hi plegkody! You've successfully authenticated, but GitHub does not provide shell access.
```

Важно: `authorized_keys` на VM нужен только для входа на VM и не участвует в аутентификации в GitHub.

=====================


Клонирование:

```bash
cd /srv/metapromt/repos
git clone git@github.com:plegkody/metapromt_platform.git
```
>>>DONE 10.10.2026 (smartape-1, prod): репозиторий склонирован в `/srv/metapromt/repos/metapromt_platform` (57 MB, ветка `main`). **Важно:** актуальный remote — `git@github.com:plegkody/platform.git` (не `metapromt_platform`, такое имя даёт `Repository not found`); клонируем в каталог `metapromt_platform` для совместимости с путями runbook. Доступ по SSH — через проброшенный ssh-agent (`~/.ssh/agent`, ключ plegkody2), `ssh -T git@github.com` → `Hi plegkody!`.

Если вы предпочитаете SSH (рекомендуется для приватных репо) — настройте ключи в `~/.ssh/` и клонируйте через `git@github.com:...`.

## 8) Backend (FastAPI) — venv, зависимости, systemd, Nginx reverse proxy

Подробные принципы reverse proxy и пример unit-файла: `metapromt_infra: servers/_archive/metapromt-vm-ru-1/docs/nginx_and_wp.md` (раздел “FastAPI”).

### 7.1 Python и venv

```bash
sudo apt -y install python3.11 python3.11-venv python3-pip
```
>>>DONE

Создайте venv для backend:

```bash
cd /srv/metapromt/repos/metapromt_platform/be
python3.11 -m venv /srv/metapromt/repos/metapromt_platform/.venv
/srv/metapromt/repos/metapromt_platform/.venv/bin/python -m pip install -U pip
/srv/metapromt/repos/metapromt_platform/.venv/bin/pip install -r requirements.txt
```

### 7.1.1 Браузер Playwright и системные библиотеки (для парсинга сайтов, crawl4ai)

> **Обязательный шаг.** `pip install -r be/requirements.txt` ставит только Python-пакет
> `playwright` (зависимость `crawl4ai`). Бинарник браузера и **системные** библиотеки, которые
> он подгружает (`libnspr4`, `libnss3`, `libatk*`, `libgbm`, `libasound`, …), pip **не**
> устанавливает. Без них `web_scrape` падает на каждой странице с
> `TargetClosedError` / `error while loading shared libraries: libnspr4.so`.
> На старом проде это ставилось вручную; на новом сервере шаг был пропущен — парсинг не работал.

Установить браузер и системные зависимости (нужен `sudo`):

```bash
export PLAYWRIGHT_BROWSERS_PATH=/srv/metapromt/platform_data/playwright_browsers
/srv/metapromt/repos/metapromt_platform/.venv/bin/python -m playwright install-deps chromium
/srv/metapromt/repos/metapromt_platform/.venv/bin/python -m playwright install chromium
```

Начиная с текущей версии это делается автоматически: при деплое backend
(`scripts/deploy_after_pull.sh`, группа `pip` / полный деплой) вызывается идемпотентный
`scripts/install_playwright_browsers.sh` (см. §7.6). Каталог браузеров берётся из
`PLAYWRIGHT_BROWSERS_PATH` в `be/.env`.

### 7.2 Переменные окружения backend

Создайте `be/.env` на VM и задайте значения (без коммита в git).
Минимально обычно нужны:
- `POSTGRES_CONNECTION_STRING`
- `POSTGRES_SCHEMA`
- `AGE_GRAPH_NAME_PROD`
- `AGE_GRAPH_NAME_TEST`
- `LANGFUSE_BASE_URL`
- (и ключи Langfuse) `LANGFUSE_PUBLIC_KEY`, `LANGFUSE_SECRET_KEY`

**Обязательно для production (независимо от режима split/combined):**
- `POSTGRES_USE_CONNECTION_POOL=true` — пул соединений к БД. Должен быть **включён всегда**:
  он ограничивает число соединений и не даёт процессу открывать **новое** TCP-соединение на
  каждую операцию (иначе растут файловые дескрипторы — это прямо усиливает класс сбоя
  инцидента [#115]). Размер — `POSTGRES_POOL_MAX` (по умолчанию 10); суммарно
  `(web-воркеры + worker) × POSTGRES_POOL_MAX` держать ниже серверного `max_connections`.
  Пул **не** привязан к web/worker split — включается всегда, отдельным параметром `.env`.
  Реализация: `be/src/db/database_postgres.py`; статус — `GET /health/pool`.

Где эти переменные используются — см. правила `/.cursor/rules/dev_environment.mdc` и `/.cursor/rules/metapromt_com.mdc` (раздел LLM/Langfuse).

Каноничная модель **прав на `be/.env`, пользователя `www-data` и Alembic** (почему API может работать, а миграции — нет): см. `metapromt_infra: servers/_archive/metapromt-vm-ru-1/docs/backend_env_permissions_and_migrations.md`.

>>>DONE
### 7.3 systemd unit для FastAPI

Создайте unit:

```bash
sudo nano /etc/systemd/system/metapromt-api.service
```

Рекомендуемый вариант (запуск от `www-data`, слушаем localhost):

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
ExecStart=/srv/metapromt/repos/metapromt_platform/.venv/bin/uvicorn src.main:app --host 127.0.0.1 --port 8000 --timeout-graceful-shutdown 15
Restart=always
RestartSec=2
TimeoutStopSec=25
LimitNOFILE=65536

[Install]
WantedBy=multi-user.target
```
>>>DONE

> **`LimitNOFILE=65536` — обязательно.** Дефолтный лимит systemd (`DefaultLimitNOFILE=1024:524288`) даёт **soft-лимит всего 1024** — слишком мало для backend: при утечке/накоплении открытых соединений (например, к LiteLLM) процесс упирается в 1024 дескриптора и портал перестаёт отвечать (инцидент [#115], задача [#134]). Тот же лимит закрепите в unit тест-контура `metapromt-api-test` (см. `docs/contours_and_ports.md`). Проверка после рестарта: `systemctl show metapromt-api -p LimitNOFILE` → `65536`; `awk '/Max open files/{print $4, $5}' /proc/$(systemctl show metapromt-api -p MainPID --value)/limits` → `65536 65536`.

> **`TimeoutStopSec=25` + `--timeout-graceful-shutdown 15` — обязательно.** Долгоживущий SSE-поток (`GET /organizations/{id}/events/stream`) не давал uvicorn завершиться: он ждал закрытия соединений бесконечно, и каждый рестарт/деплой заканчивался `stop-sigterm timed out` → SIGKILL через 90 с (задача [#160]). Приложение теперь само будит SSE-потоки по SIGTERM, поэтому штатная остановка занимает ~1–2 с; `--timeout-graceful-shutdown` ограничивает ожидание остальных соединений, `TimeoutStopSec` — последний рубеж systemd. В split-режиме оба параметра пишет `scripts/worker_split.sh` в drop-in `split.conf` (см. §7.3.1 и `docs/contours_and_ports.md`).


Подготовка прав на директории.

Рекомендуемая схема для VM: **git checkout и `.venv` принадлежат администратору / deploy-пользователю** (например `plegkody`), а runtime-пользователь сервиса `www-data` получает только тот доступ, который нужен для чтения конфигурации и запуска backend. Не передавайте владение самим репозиторием пользователю `www-data`: это создаёт проблемы с `git pull`, `npm ci` и обычным обслуживанием репозитория.

```bash
sudo chown -R "$USER":"$USER" /srv/metapromt/repos/metapromt_platform
sudo chown "$USER":www-data /srv/metapromt/repos/metapromt_platform/be/.env
sudo chmod 640 /srv/metapromt/repos/metapromt_platform/be/.env
```

Важно: **не делайте `be/.env` владельцем `root`**, если деплой-пользователь (`$USER`) должен читать файл для `git pull`/`deploy_after_pull.sh`/ручного `alembic`. Вариант `root:www-data` + `640` оставляет чтение только `root` и `www-data` — тогда миграции из-под `$USER` ломаются (см. `backend_env_permissions_and_migrations.md` и поведение `scripts/deploy_after_pull.sh`).

**Org-scoped file storage (uploads):** не используйте `FILE_STORAGE_BASE_DIR="data"` на production — это `be/data/` внутри checkout, и `www-data` не сможет создавать каталоги организаций (upload → HTTP 500). Каноничный путь вне git — на выделенном HDD:

```bash
sudo mkdir -p /srv/metapromt/storage/organizations
sudo chown -R www-data:www-data /srv/metapromt/storage/organizations
```

В `be/.env`:

```env
FILE_STORAGE_BASE_DIR="/srv/metapromt/storage/organizations"
BACKUP_STORAGE_BASE_DIR="/srv/metapromt/storage/organizations"
```

Проверка и чеклист деплоя: `metapromt_infra: servers/_archive/metapromt-vm-ru-1/docs/backend_env_permissions_and_migrations.md` (раздел **`FILE_STORAGE_BASE_DIR`**). После смены `.env` — `sudo systemctl restart metapromt-api metapromt-worker`.

> Раскладка дисков (SSD vs HDD) и структура выделенного хранилища: `metapromt_infra: servers/_archive/metapromt-vm-ru-1/docs/storage_layout.md`.

>>>DONE

Включить сервис:

```bash
sudo systemctl daemon-reload
sudo systemctl enable --now metapromt-api
sudo systemctl status metapromt-api --no-pager
```

```
plegkody@metapromt.ru:/srv/metapromt/repos/metapromt_platform/be$ sudo systemctl daemon-reload
plegkody@metapromt.ru:/srv/metapromt/repos/metapromt_platform/be$ sudo systemctl enable --now metapromt-api
Created symlink /etc/systemd/system/multi-user.target.wants/metapromt-api.service → /etc/systemd/system/metapromt-api.service.
plegkody@metapromt.ru:/srv/metapromt/repos/metapromt_platform/be$ sudo systemctl status metapromt-api --no-pager
● metapromt-api.service - MetaPromt FastAPI
     Loaded: loaded (/etc/systemd/system/metapromt-api.service; enabled; vendor preset: enabled)
     Active: active (running) since Thu 2026-03-05 10:07:52 UTC; 5s ago
   Main PID: 876858 (uvicorn)
      Tasks: 6 (limit: 9474)
     Memory: 60.3M
        CPU: 1.175s
     CGroup: /system.slice/metapromt-api.service
             └─876858 /srv/metapromt/repos/metapromt_platform/.venv/bin/python /srv/metapromt/repos/metapromt_platform/…

Mar 05 10:07:52 metapromt.ru systemd[1]: Started MetaPromt FastAPI.
Mar 05 10:07:53 metapromt.ru uvicorn[876858]: INFO:     Started server process [876858]
Mar 05 10:07:53 metapromt.ru uvicorn[876858]: INFO:     Waiting for application startup.
Mar 05 10:07:53 metapromt.ru uvicorn[876858]: INFO:     Application startup complete.
Mar 05 10:07:53 metapromt.ru uvicorn[876858]: INFO:     Uvicorn running on http://127.0.0.1:8000 (Press CTR…o quit)
Hint: Some lines were ellipsized, use -l to show in full.
```

Проверка health (если есть endpoint):

```bash
curl -fsS "http://127.0.0.1:8000/health" || true
```

```
plegkody@metapromt.ru:/srv/metapromt/repos/metapromt_platform/be$ curl -fsS "http://127.0.0.1:8000/health" || true
{"status":"ok"}
```
>>>DONE

### 7.3.1 Разделение web/worker (split) — ОБЯЗАТЕЛЬНО для production и test

Production и test **обязаны** работать в режиме **split** (web-tier обслуживает HTTP; worker-tier — фоновые producer-службы в единственном процессе). Combined-режим (один uvicorn) — единая точка отказа: рост памяти / блокировка event loop бьёт одновременно и по чату, и по агентам (инцидент #296). Режим управляется ОДНИМ скриптом; откат — `disable`.

```bash
cd /srv/metapromt/repos/metapromt_platform

# PROD (по умолчанию: metapromt-api / metapromt-worker, порт 8000, --workers 3):
scripts/worker_split.sh enable

# TEST (свой repo/venv/env и СВОЙ порт 8001):
API_SERVICE=metapromt-api-test WORKER_SERVICE=metapromt-worker-test \
  REPO=/srv/metapromt/repos/metapromt_platform_test \
  VENV=/srv/metapromt/repos/metapromt_platform_test/.venv \
  ENVFILE=/srv/metapromt/repos/metapromt_platform_test/be/.env.test \
  API_PORT=8001 scripts/worker_split.sh enable
```

Предпосылка (проверяется автоматически): `REALTIME_EVENT_BUS=postgres` в env контура — обязательно при `--workers > 1` (иначе realtime/SSE не доходит до клиентов).

Проверка (для каждого контура):

```bash
systemctl is-active metapromt-worker metapromt-worker-test
sudo journalctl -u metapromt-api      | grep "Background workers disabled"   # web: producer-службы выключены
sudo journalctl -u metapromt-api-test | grep "Background workers disabled"
sudo journalctl -u metapromt-worker      | grep "Background worker process started"
sudo journalctl -u metapromt-worker-test | grep "Background worker process started"
curl -fsS http://127.0.0.1:8000/health   # {"status":"ok"}  (prod)
curl -fsS http://127.0.0.1:8001/health   # {"status":"ok"}  (test)

# Грациозная остановка (task #160): drop-in split.conf содержит TimeoutStopSec=25,
# а ExecStart — --timeout-graceful-shutdown 15.
systemctl show metapromt-api      -p TimeoutStopUSec   # TimeoutStopUSec=25s
systemctl show metapromt-api-test -p TimeoutStopUSec   # TimeoutStopUSec=25s
systemctl show metapromt-api -p ExecStart | grep -o -- '--timeout-graceful-shutdown [0-9]*'
time sudo systemctl restart metapromt-api              # ожидаемо ~1-2 с; в журнале нет
                                                       # "Waiting for connections to close" / "stop-sigterm timed out"
```

Почему это обязательный шаг: без split долгий агентский вызов / фоновая синхронизация блокируют web и «вешают» портал (см. `docs/dev/perf_nonblocking_background_and_worker_split.md`). Прежний прод работал в split (`metapromt_infra: servers/_archive/metapromt-vm-ru-1/docs/web_worker_split.md`); на новый сервер его не перенесли — регресс. Ресайклинг воркеров сознательно НЕ включается (его не было и в прежней конфигурации).

Дизайн и детали: `metapromt_infra: servers/_archive/metapromt-vm-ru-1/docs/web_worker_split.md`, `docs/dev/perf_nonblocking_background_and_worker_split.md`. Задача: **#312**.

>>>DONE 13.10.2026 (smartape-1, prod + test): split включён на ОБОИХ контурах скриптом `scripts/worker_split.sh` (скрипт обобщён параметрами `API_HOST`/`API_PORT`). Прод — 3 web-воркера + `metapromt-worker`; тест — 3 web-воркера + `metapromt-worker-test` (порт 8001). Проверено: `Background workers disabled` в web-логах, `Background worker process started` в worker-логах, `/health` = ok на обоих. До этого новый сервер был в combined-режиме (регресс относительно прежнего прода).

### 7.4 Nginx конфиг для `portal.metapromt.ru` → FastAPI

Важно: `portal.metapromt.ru` в текущей схеме является **общим доменом портала для всех организаций**. UI не должен пытаться выводить организацию из hostname/subdomain; текущая организация определяется backend-аутентификацией и `me.org_id`.

1) DNS: `portal.metapromt.ru` (и при необходимости `metapromt.ru`) → `91.219.151.244`.

2) Создать site-файл и включить его:

```bash
sudo nano /etc/nginx/sites-available/portal.metapromt.ru
```

Содержимое (явная конфигурация):

```nginx
server {
    listen 80;
    server_name portal.metapromt.ru;

    access_log /var/log/nginx/portal.metapromt.ru.access.log;
    error_log  /var/log/nginx/portal.metapromt.ru.error.log;

    client_max_body_size 50m;

    location / {
        proxy_pass http://127.0.0.1:8000;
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

Включить сайт и перезагрузить Nginx:

```bash
sudo ln -sf /etc/nginx/sites-available/portal.metapromt.ru /etc/nginx/sites-enabled/
sudo nginx -t
sudo systemctl reload nginx
```

3) Выпустить сертификат для `portal.metapromt.ru`:

```bash
sudo certbot --nginx -d portal.metapromt.ru
```

Если нужен один сертификат на несколько доменов (например `metapromt.ru` и `portal.metapromt.ru`):

```bash
sudo certbot --nginx -d metapromt.ru -d portal.metapromt.ru
```

В этом случае добавьте в `server_name` в конфиге выше оба имени: `server_name metapromt.ru portal.metapromt.ru;` и при необходимости настройте отдельные vhost для корневого домена.

4) Проверить конфиг и сертификаты:

```bash
sudo nginx -t
sudo systemctl reload nginx
sudo certbot certificates
sudo certbot renew --dry-run
```

Поддомен `portal.test.metapromt.ru` (staging) в этом runbook не описан; его настройку можно добавить отдельно позже.

### 7.5 UI (React/Vite) — запуск dev и раздача через Nginx

UI находится в репозитории в каталоге `ui/` и по умолчанию работает **same-origin** с backend через префикс `/api` (в dev режиме Vite проксирует `/api` на backend, чтобы избежать CORS).

#### Предусловия: Node.js + npm

На VM нужны `node` и `npm`. Установка требует прав root (используйте `sudo`).

Важно:
- Для текущих зависимостей UI нужен Node.js **>= 22** (иначе будут `npm warn EBADENGINE` и возможные проблемы при установке/сборке).
- `npm ci` не должен запускаться от `root` и не должен выполняться в checkout, владельцем которого является другой пользователь. Держите репозиторий под вашим административным пользователем (например `plegkody`), а не под `www-data`.

Если видите `EACCES: permission denied, mkdir .../ui/node_modules`, поправьте владельца каталога UI под вашего пользователя и повторите установку:

```bash
sudo chown -R "$USER":"$USER" /srv/metapromt/repos/metapromt_platform/ui
```

Рекомендуемый вариант (Node.js 22 LTS):

```bash
sudo apt update
sudo apt -y install ca-certificates curl
curl -fsSL https://deb.nodesource.com/setup_22.x | sudo -E bash -
sudo apt -y install nodejs
node -v
npm -v
```

```
plegkody@metapromt.ru:/srv/metapromt/repos/metapromt_platform/ui$ node -v
v20.20.1
plegkody@metapromt.ru:/srv/metapromt/repos/metapromt_platform/ui$ npm -v
10.8.2
```

#### Dev (локально / на VM только для отладки; наружу не публиковать)

1) Установить зависимости UI:

```bash
cd /srv/metapromt/repos/metapromt_platform/ui
npm ci
```

2) Запустить dev-сервер. По умолчанию backend ожидается на `http://localhost:8000`, но можно указать явный target:

```bash
cd /srv/metapromt/repos/metapromt_platform/ui
VITE_BACKEND_TARGET="http://127.0.0.1:8000" npm run dev -- --host 127.0.0.1
```

#### Production (рекомендуется): статическая сборка + Nginx

1) Собрать UI:

```bash
cd /srv/metapromt/repos/metapromt_platform/ui
npm ci
npm run build
```

```
plegkody@metapromt.ru:/srv/metapromt/repos/metapromt_platform/ui$ npm ci
npm warn EBADENGINE Unsupported engine {
npm warn EBADENGINE   package: 'camera-controls@3.1.2',
npm warn EBADENGINE   required: { node: '>=22.0.0', npm: '>=10.5.1' },
npm warn EBADENGINE   current: { node: 'v20.20.1', npm: '10.8.2' }
npm warn EBADENGINE }

added 225 packages, and audited 226 packages in 12s

29 packages are looking for funding
  run `npm fund` for details

1 high severity vulnerability

To address all issues, run:
  npm audit fix

Run `npm audit` for details.
plegkody@metapromt.ru:/srv/metapromt/repos/metapromt_platform/ui$ npm run build

> ui@0.0.0 build
> tsc -b && vite build

vite v7.3.1 building client environment for production...
✓ 4176 modules transformed.
dist/index.html                     0.46 kB │ gzip:   0.29 kB
dist/assets/index-Dhfk1w7j.css     28.02 kB │ gzip:   6.21 kB
dist/assets/index-BjhG8cmD.js   2,039.53 kB │ gzip: 593.56 kB

(!) Some chunks are larger than 500 kB after minification. Consider:
- Using dynamic import() to code-split the application
- Use build.rollupOptions.output.manualChunks to improve chunking: https://rollupjs.org/configuration-options/#output-manualchunks
- Adjust chunk size limit for this warning via build.chunkSizeWarningLimit.
✓ built in 23.01s
```

2) Разложить статические файлы (сборка попадает в `ui/dist/`):

```bash
sudo mkdir -p /var/www/portal.metapromt.ru
sudo rsync -a --delete /srv/metapromt/repos/metapromt_platform/ui/dist/ /var/www/portal.metapromt.ru/
sudo chown -R www-data:www-data /var/www/portal.metapromt.ru
```

### 7.6 Автодеплой после `git pull`

Деплой выполняется автоматически после `git pull` через версионируемый скрипт
`scripts/deploy_after_pull.sh` и Git hook `.githooks/post-merge`. Скрипт **выборочно**
пересобирает и перезапускает только то, что реально изменилось (подробности:
`docs/dev/deploy_selective_restart.md`):

- изменились `be/src/**`, `be/requirements.txt` или `be/alembic/**` → переустановка
  backend-зависимостей (если нужно), миграции (если нужно), рестарт `metapromt-api`
  и `metapromt-worker`;
- изменились файлы UI (`ui/**`) → `npm ci` (если менялись зависимости) + `npm run build` +
  выкладка `ui/dist/` в `/var/www/portal.metapromt.ru/`;
- изменились только `docs/**`, `*.md` и т.п. → **ничего** не пересобирается и не перезапускается.

Важно:
- у Git **нет** штатного `post-pull` hook; ближайший корректный механизм — `post-merge`;
- этот hook сработает после `git pull`, если pull **реально применил изменения**;
- если `git pull` отвечает `Already up to date`, hook не запускается;
- если вы используете `git pull --rebase` или включите rebase-based pull по умолчанию, `post-merge` тоже не сработает.

Установка на VM :

```bash
cd /srv/metapromt/repos/metapromt_platform
chmod +x scripts/deploy_after_pull.sh .githooks/post-merge
git config core.hooksPath .githooks
```

Что делает `scripts/deploy_after_pull.sh` (в зависимости от того, что изменилось):
- определяет изменённые файлы через `git diff --name-only PREV_HEAD..HEAD` и группирует их;
- при изменении `be/src/**` — перезапускает `metapromt-api` и `metapromt-worker` (в split-режиме);
- при изменении `be/requirements.txt` — запускает `pip install -r be/requirements.txt`, после него — `scripts/install_playwright_browsers.sh` (идемпотентно доустанавливает браузер Playwright и его системные библиотеки, см. §7.1.1);
- при изменении `be/alembic/**` — запускает `alembic upgrade heads`;
- при изменении UI — `npm ci` (если менялись зависимости) + `npm run build` +
  `sudo rsync -a --delete ui/dist/ /var/www/portal.metapromt.ru/`;
- при изменении `scripts/**` / `.githooks/**` / `docs/**` / `*.md` — **ничего** не пересобирает
  и не перезапускает (деплой-скрипт исполняется сам, ops-скрипты запускаются вручную);
- в конце печатает сводку: какие сервисы перезапущены (список) или `none`, и пересобирался ли UI;
- после рестарта backend проверяет, что сервис активен, и ждёт готовности `http://127.0.0.1:8000/health` с повторами;
- если backend не поднялся вовремя, печатает `systemctl status` и последние строки `journalctl` для `metapromt-api`.

Для принудительного полного деплоя: `./scripts/deploy_after_pull.sh --force` (или `FORCE=1`).

Практическое замечание:
- deploy-скрипт использует `sudo` для выкладки UI и перезапуска сервиса;
- если sudo-кеш истёк, во время `git pull` может потребоваться ввод пароля;
- чтобы избежать неожиданной паузы перед pull, можно заранее обновить sudo timestamp:

```bash
sudo -v
git pull
```

#### 7.6.1 Зафиксировать executable-биты в Git с локального Windows 11

Если вы меняете shell-скрипты на Windows 11, сама файловая система Windows не хранит Linux executable-bit как POSIX-право. Для таких файлов бит нужно **зафиксировать в Git index**, чтобы на Linux-сервере после checkout/pull они восстанавливались автоматически.

На локальном компьютере Windows 11, из корня репозитория:

```powershell
git update-index --chmod=+x scripts/deploy_after_pull.sh
git update-index --chmod=+x .githooks/post-merge
git diff --summary
```

Ожидаемо в `git diff --summary` вы увидите изменение режима файла, например `mode change 100644 => 100755`.

После этого закоммитьте и отправьте изменение как обычный коммит:

```powershell
git add scripts/deploy_after_pull.sh .githooks/post-merge
git commit -m "Fix executable bits for deploy scripts"
git push
```

Практическое замечание:
- если файл уже отслеживается Git, достаточно `git update-index --chmod=+x ...`;
- если вы потом создадите новые `*.sh` или Git hooks, для них нужно повторить этот шаг;
- на сервере после получения такого коммита дополнительный `chmod +x` обычно больше не нужен.

```
[2026-03-07 13:34:50] Deploying UI build to /var/www/portal.metapromt.ru
[2026-03-07 13:34:51] Restarting backend service metapromt-api
[2026-03-07 13:34:51] Backend service is active
[2026-03-07 13:34:51] Checking backend health endpoint http://127.0.0.1:8000/health
curl: (7) Failed to connect to 127.0.0.1 port 8000 after 0 ms: Connection refused
[2026-03-07 13:34:51] Backend healthcheck attempt 1/30 failed; waiting 2s
curl: (7) Failed to connect to 127.0.0.1 port 8000 after 0 ms: Connection refused
[2026-03-07 13:34:54] Backend healthcheck attempt 2/30 failed; waiting 2s
curl: (7) Failed to connect to 127.0.0.1 port 8000 after 0 ms: Connection refused
[2026-03-07 13:34:56] Backend healthcheck attempt 3/30 failed; waiting 2s
curl: (7) Failed to connect to 127.0.0.1 port 8000 after 0 ms: Connection refused
[2026-03-07 13:34:58] Backend healthcheck attempt 4/30 failed; waiting 2s
[2026-03-07 13:35:00] Backend healthcheck passed
[2026-03-07 13:35:00] Post-pull deployment finished successfully
[post-merge] deployment finished successfully.
```


3) Вариант Nginx-конфига для `portal.metapromt.ru`, если домен должен **отдавать UI** и **проксировать API** на FastAPI (SPA fallback на `index.html`):

```nginx
server {
    listen 80;
    server_name portal.metapromt.ru;

    access_log /var/log/nginx/portal.metapromt.ru.access.log;
    error_log  /var/log/nginx/portal.metapromt.ru.error.log;

    root /var/www/portal.metapromt.ru;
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

    # ОБЯЗАТЕЛЬНО: гостевые внешние ссылки. Роутеры `sharing` и `public_chat`
    # смонтированы в КОРНЕ FastAPI (без префикса /api/v1), поэтому их нужно
    # проксировать явно — иначе сработает SPA-fallback (`try_files ... /index.html`),
    # гостю вернётся HTML вместо JSON и браузер упадёт с «Unexpected token '<'».
    # Ломает демостенды, ссылки на файлы, LMS-потоки, sandbox-access (всё через /sharing/).
    location ^~ /sharing/ {
        proxy_pass http://127.0.0.1:8000;
        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header Connection "";
        proxy_buffering off;
        proxy_read_timeout 3600s;
        proxy_send_timeout 3600s;
    }

    # ОБЯЗАТЕЛЬНО: гостевое API встроенных чат-виджетов (`public_chat`, корень).
    location ^~ /public/ {
        proxy_pass http://127.0.0.1:8000;
        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header Connection "";
        proxy_buffering off;
        proxy_read_timeout 3600s;
        proxy_send_timeout 3600s;
    }

    # Встроенный чат-виджет: `widget.js` — ES-модуль, его тянет сторонний сайт
    # (cross-origin), ES-модулям нужен CORS. Задача #447.
    location = /widget.js {
        try_files $uri =404;
        add_header Access-Control-Allow-Origin "*" always;
    }

    location ^~ /assets/ {
        try_files $uri =404;
        expires 30d;
        add_header Cache-Control "public, max-age=2592000, immutable";
        add_header Access-Control-Allow-Origin "*" always;
    }

    location / {
        try_files $uri $uri/ /index.html;
    }
}
```

> **ОБЯЗАТЕЛЬНЫЙ шаг (любой новый сервер / репровизн).** В конфиге
> `portal.metapromt.ru` **и** `portal.test.metapromt.ru` ДОЛЖНЫ присутствовать
> `location ^~ /sharing/` и `location ^~ /public/` (проксирование на бэкенд). Без них
> SPA-fallback (`location /`) отдаёт гостю `index.html` вместо JSON, и **все внешние
> ссылки** платформы (демостенды, ссылки на файлы, LMS-потоки, sandbox-access) молча
> не работают. Backend-порт по контурам: prod → `127.0.0.1:8000`, test → `127.0.0.1:8001`.
> Проверка: `curl -sD- https://portal.metapromt.ru/sharing/<token>/resolve` должен вернуть
> `Content-Type: application/json` (а не `text/html`). Задача **#328**.
>
> **gzip.** На этом же сервере обязательно должен быть настроен gzip для JS/CSS/JSON
> (см. §2.4). Без него статика уходит сырой — UI грузится в разы дольше. Задача **#410**.

Дальше — включение site, `nginx -t`, `systemctl reload nginx`, и выпуск сертификата — как в шагах выше.

>>>DONE 13.10.2026 (smartape-1, prod + test): в vhost `portal.metapromt.ru` (:8000) и `portal.test.metapromt.ru` (:8001) добавлены `location ^~ /sharing/` и `location ^~ /public/` (проксирование на бэкенд), а также CORS для `widget.js` и `/assets/` (#447). Ранее проксировался только `/api/` — новый сервер унаследовал этот дефект (на прежнем проде `.com` `/sharing/` и `/public/` были настроены, при миграции на SmartApe потерялись). Проверено: `https://portal.metapromt.ru/sharing/<token>/resolve` и тот же путь на тесте → `200 application/json` (демостенд МузZone и sandbox-access резолвятся); публичный `/sharing/` и `/public/` доходят до бэкенда. Бэкапы vhost: `<file>.bak.<ts>`. Задача **#328**.

>>>DONE 10.10.2026 (smartape-1, prod): backend (FastAPI) + UI + автодеплой развёрнуты.
- **Python**: на Ubuntu 26.04 системный Python 3.14.4; venv создан `python3 -m venv` в `/srv/metapromt/repos/metapromt_platform/.venv`; `pip install -r be/requirements.txt` прошёл (psycopg2-binary и PyYAML собрались из исходников под cp314). Дополнительно установлен `psycopg[binary]` 3.3.6 (не в requirements): SQLAlchemy 2.1 по умолчанию использует драйвер psycopg (v3), и без него `alembic` падал с `ModuleNotFoundError: No module named 'psycopg'`. **Рекомендация: добавить `psycopg[binary]` в `be/requirements.txt`.**
- **be/.env**: сгенерирован на сервере (секреты `openssl`, `.env` 600/640, `plegkody:www-data`): `POSTGRES_CONNECTION_STRING` → `127.0.0.1:5455/metapromt`, `POSTGRES_SCHEMA=metapromt`, storage на `/srv/metapromt/storage/organizations`, crawl4ai/playwright paths, `PUBLIC_BASE_URL=https://portal.metapromt.ru`, Langfuse-ключи из prod Langfuse, `DEFAULT_MAIN_ORG_*` = MetaPromt/metapromt, супер-админ `superadmin@metapromt.ru` (пароль в `be/.env`). `LITELLM_VIRTUAL_KEY` оставлен плейсхолдером (оператор впишет позже).
- **Схема БД**: на чистой БД `alembic upgrade heads` не работает (baseline — пустой stamp, базовые таблицы создаются репозиториями). Порядок: **остановить API → `DROP SCHEMA metapromt CASCADE` → `python -m src.scripts.init_dev_schema --schema metapromt`** (базовые таблицы + Alembic до head) → запуск API (startup-bootstrap создаёт/выравнивает main org + супер-админа и заменяет placeholder-пароль). Граф AGE `metapromt_graph` создан.
- **systemd**: `/etc/systemd/system/metapromt-api.service` (User=www-data, `uvicorn src.main:app --host 127.0.0.1 --port 8000`), enabled+active; `curl 127.0.0.1:8000/health` → `{"status":"ok"}`.
- **UI**: Node 22.23.3 (nodesource), `npm ci` + `npm run build`, выложено в `/var/www/portal.metapromt.ru` (www-data).
- **Автодеплой**: `core.hooksPath=.githooks`, скрипты исполнимы. Нюанс: `scripts/deploy_after_pull.sh` по умолчанию выкладывает UI в `/var/www/portal.metapromt.com`; создан симлинк `/var/www/portal.metapromt.com → /var/www/portal.metapromt.ru` (rsync следует за ним), чтобы не менять репозиторий.
- **Nginx/TLS**: vhost `portal.metapromt.ru` (статика UI + `location /api/` → FastAPI с `proxy_buffering off` для SSE, SPA-fallback), сертификат Let's Encrypt выпущен, http→https 301. Внешне: `https://portal.metapromt.ru/` → 200 (SPA «MetaPromt»), `/api/*` проксируется на backend.

## 9) Финальные проверки “всё поднято”

### 9.1 Сервисы ОС

```bash
systemctl status nginx --no-pager
systemctl status docker --no-pager
```

### 9.2 Docker-сервисы

```bash
docker ps --format "table {{.Names}}\t{{.Status}}\t{{.Ports}}"
```

```
plegkody@metapromt.ru:/etc/nginx/sites-available$ docker ps --format "table {{.Names}}\t{{.Status}}\t{{.Ports}}"
NAMES                        STATUS                PORTS
langfuse-langfuse-web-1      Up 3 days             0.0.0.0:3000->3000/tcp, [::]:3000->3000/tcp
langfuse-langfuse-worker-1   Up 3 days             127.0.0.1:3030->3030/tcp
langfuse-postgres-1          Up 3 days (healthy)   127.0.0.1:5432->5432/tcp
langfuse-redis-1             Up 3 days (healthy)   127.0.0.1:6379->6379/tcp
langfuse-clickhouse-1        Up 3 days (healthy)   127.0.0.1:8123->8123/tcp, 127.0.0.1:9000->9000/tcp, 9009/tcp
langfuse-minio-1             Up 3 days (healthy)   0.0.0.0:9090->9000/tcp, [::]:9090->9000/tcp, 127.0.0.1:9091->9001/tcp
metapromt-age                Up 4 days (healthy)   127.0.0.1:5455->5432/tcp
```


### 9.3 Порты: ничего лишнего наружу

Убедитесь, что внутренние сервисы слушают только `127.0.0.1`:

```bash
sudo ss -lntp | sed -n '1p;/\:8000 /p;/\:3000 /p;/\:5455 /p;/\:5432 /p;/\:9090 /p;/\:9000 /p'
```

```
plegkody@metapromt.ru:/etc/nginx/sites-available$ sudo ss -lntp | sed -n '1p;/\:8000 /p;/\:3000 /p;/\:5455 /p;/\:5432 /p;/\:9090 /p;/\:9000 /p'
State  Recv-Q Send-Q Local Address:Port  Peer Address:PortProcess                                                       
LISTEN 0      4096         0.0.0.0:3000       0.0.0.0:*    users:(("docker-proxy",pid=1069020,fd=8))                    
LISTEN 0      2048       127.0.0.1:8000       0.0.0.0:*    users:(("uvicorn",pid=876858,fd=13))                         
LISTEN 0      4096       127.0.0.1:9000       0.0.0.0:*    users:(("docker-proxy",pid=1067088,fd=8))                    
LISTEN 0      4096         0.0.0.0:9090       0.0.0.0:*    users:(("docker-proxy",pid=1067011,fd=8))                    
LISTEN 0      4096       127.0.0.1:5455       0.0.0.0:*    users:(("docker-proxy",pid=669516,fd=8))                     
LISTEN 0      4096       127.0.0.1:5432       0.0.0.0:*    users:(("docker-proxy",pid=1066921,fd=8))                    
LISTEN 0      4096            [::]:3000          [::]:*    users:(("docker-proxy",pid=1069026,fd=8))                    
LISTEN 0      4096            [::]:9090          [::]:*    users:(("docker-proxy",pid=1067018,fd=8)) 
```

Ожидаемо:
- `:80` и `:443` — на `0.0.0.0`/`::` (Nginx edge)
- `:8000` (FastAPI), `:3000` (Langfuse UI), `:5455` (Postgres/AGE host port) — только на `127.0.0.1`

### 9.4 TLS/Certbot

```bash
sudo certbot certificates
sudo certbot renew --dry-run
```

## 10) Post-Deployment And Support

Этот раздел — короткая operational-шпаргалка после деплоя: как проверить, что сервисы живы, где смотреть логи и какие команды использовать для ежедневной поддержки.

### 10.1 Общая быстрая проверка

```bash
hostname
docker ps --format "table {{.Names}}\t{{.Status}}\t{{.Ports}}"
systemctl status nginx --no-pager
sudo systemctl status metapromt-api --no-pager
curl -fsS "http://127.0.0.1:8000/health"
curl -I "https://portal.metapromt.ru"
```

### 10.2 Backend (`metapromt-api`)

Статус  и перезапуск:

```bash
sudo systemctl status metapromt-api --no-pager
sudo systemctl restart metapromt-api
sudo systemctl stop metapromt-api
sudo systemctl start metapromt-api
```

Логи:

```bash
sudo journalctl -u metapromt-api -n 200 --no-pager
sudo journalctl -u metapromt-api -f
```

Проверка health endpoint:

```bash
curl -fsS "http://127.0.0.1:8000/health"
```

Проверка окружения и кода:

```bash
ls -l /srv/metapromt/repos/metapromt_platform/be/.env
ls -l /srv/metapromt/repos/metapromt_platform/.venv/bin/python
git -C /srv/metapromt/repos/metapromt_platform status
```

### 10.3 UI (`portal.metapromt.ru`)

Важно: production UI в этой схеме — это **статическая сборка**, которую отдаёт Nginx. Поэтому “логов UI как процесса” нет: смотрите Nginx access/error logs и содержимое каталога сборки.

Важно: `portal.metapromt.ru` — **единый портал** для всех организаций. Организация пользователя не выводится из доменного имени; UI должен получать её через backend после логина.

Проверка файлов сборки:

```bash
ls -la /var/www/portal.metapromt.ru
ls -la /var/www/portal.metapromt.ru/assets
```

Проверка сайта и статики:

```bash
curl -I "https://portal.metapromt.ru"
curl -I "https://portal.metapromt.ru/assets/"
```

Логи UI через Nginx:

```bash
sudo tail -n 100 /var/log/nginx/portal.metapromt.ru.access.log
sudo tail -n 100 /var/log/nginx/portal.metapromt.ru.error.log
```

Если используете автодеплой после `git pull`, ручной запуск выкладки можно повторить так:

```bash
cd /srv/metapromt/repos/metapromt_platform
./scripts/deploy_after_pull.sh
```

### 10.4 Nginx и TLS

Проверка конфигурации и перезагрузка:

```bash
sudo nginx -t
sudo systemctl reload nginx
sudo systemctl restart nginx
sudo systemctl status nginx --no-pager
```

Логи:

```bash
sudo journalctl -u nginx -n 200 --no-pager
sudo journalctl -u nginx -f
sudo tail -n 100 /var/log/nginx/error.log
```

TLS / Certbot:

```bash
sudo certbot certificates
sudo certbot renew --dry-run
```

### 10.5 Git checkout и деплой на сервере

Статус репозитория:

```bash
cd /srv/metapromt/repos/metapromt_platform
git status
git log -n 5 --oneline
git remote -v
```

Обычный безопасный апдейт:

```bash
cd /srv/metapromt/repos/metapromt_platform
sudo -v
git pull
```

Жёсткая синхронизация с удалённой веткой (локальные изменения в tracked-файлах будут потеряны):

```bash
cd /srv/metapromt/repos/metapromt_platform
git fetch origin
git reset --hard origin/main
./scripts/deploy_after_pull.sh
```

### 10.6 PostgreSQL + Apache AGE

Общий статус контейнера:

```bash
docker ps --format "table {{.Names}}\t{{.Status}}\t{{.Ports}}" | sed -n '1p;/metapromt-age/p'
docker logs --tail=200 metapromt-age
```

Подключение в контейнер и проверка БД:

```bash
docker exec -it metapromt-age sh
psql -U "$POSTGRES_USER" -d "$POSTGRES_DB"
```

Одноразовая SQL-проверка:

```bash
docker exec -it metapromt-age sh -lc 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -c "select version();"'
docker exec -it metapromt-age sh -lc 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -c "select extname from pg_extension where extname = '\''age'\'';"'
```

Проверка порта на localhost:

```bash
sudo ss -lntp | sed -n '1p;/\:5455 /p'
```

### 10.7 Langfuse

Статус compose-проекта:

```bash
cd /srv/metapromt/langfuse
docker compose ps
```

Основные логи:

```bash
cd /srv/metapromt/langfuse
docker compose logs --tail=200 langfuse-web
docker compose logs --tail=200 langfuse-worker
docker compose logs --tail=200 postgres
docker compose logs --tail=200 redis
docker compose logs --tail=200 clickhouse
docker compose logs --tail=200 minio
```

Перезапуск compose-проекта:

```bash
cd /srv/metapromt/langfuse
docker compose up -d
docker compose restart
```

После **изменения** `/srv/metapromt/langfuse/.env` (секреты S3/MinIO, `NEXTAUTH_URL`, …) — не `restart`, а:

```bash
cd /srv/metapromt/langfuse
docker compose up -d --force-recreate langfuse-web langfuse-worker
```

См. §5.5.1.

Проверка доступности через Nginx:

```bash
curl -I "https://langfuse.metapromt.ru"
```

### 10.8 Полезные команды системы

Использование диска, памяти, аптайм:

```bash
df -h
free -h
uptime
```

Проверка слушающих портов:

```bash
sudo ss -lntp
```

Что недавно падало / перезапускалось:

```bash
systemctl --failed
sudo journalctl -p err -n 100 --no-pager
```

>>>DONE 10.10.2026 (smartape-1, prod): §9–§10 пройдены. nginx/docker/metapromt-api — active; docker: AGE + 6 контейнеров Langfuse (healthy/Up). Публично слушают только `:22/:80/:443`, все внутренние сервисы — `127.0.0.1`. TLS: сертификаты `portal.metapromt.ru` и `langfuse.metapromt.ru` (ECDSA, до 08.01.2027), `certbot renew --dry-run` — успех. Health: backend `{"status":"ok"}`, `https://portal.metapromt.ru/` → 200, `https://langfuse.metapromt.ru/api/public/health` → 200, http→https 301. Login smoke: `POST /api/v1/auth/login` (superadmin из `be/.env`) → 200, access-token получен.

>>>DONE 10.10.2026 (smartape-1, TEST contour, по `contours_and_ports.md`): контуры изолированы. Postgres+AGE (`mp-test`, контейнер `metapromt-age-test`, `127.0.0.1:5456`, схема `metapromt_test`, расширения age/vector); Langfuse v3 (`mp-test-langfuse`: web 3001, worker 3031, clickhouse 8124/9001, minio 9011/9021, postgres 5433, redis 6380; `NEXTAUTH_URL=https://langfuse.test.metapromt.ru`, org/project «MetaPromt Test»); backend — отдельный systemd-юнит `metapromt-api-test` (`be/.env.test`, `127.0.0.1:8001`, `POSTGRES_SCHEMA=metapromt_test`, `LANGFUSE_BASE_URL=http://127.0.0.1:3001`); UI выложен в `/var/www/portal.test.metapromt.ru`; n8n (`mp-test-n8n`, контейнер `n8n-test`, `127.0.0.1:5679`, БД `n8n_test` в test-Postgres). Nginx: vhost `portal.test` (UI + `/api/`→8001), `langfuse.test` (→3001), `n8n.test` (→5679, basic-auth + открытые вебхуки); один сертификат Let's Encrypt на 3 домена. Проверки: `https://portal.test.metapromt.ru/` → 200 (SPA), `langfuse.test/api/public/health` → 200, `n8n.test` editor → 401, `/webhook/probe` → 404, http→https 301; login smoke обоих контуров → 200. Все internal-порты уникальны (3000/3001, 3030/3031, 5432/5433, 5455/5456, 5678/5679, 6379/6380, 8000/8001, 8123/8124, 9000/9001, 9010/9011, 9020/9021); публично — только `:22/:80/:443`.

## 11) Что делать, если что-то пошло не так (быстрый debug)

- Nginx:
  - `sudo nginx -t`
  - `sudo systemctl reload nginx`
  - `sudo journalctl -u nginx -n 200 --no-pager`
  - логи: `/var/log/nginx/*.error.log`
- Backend:
  - `sudo systemctl status metapromt-api --no-pager`
  - `sudo journalctl -u metapromt-api -n 200 --no-pager`
  - `curl -fsS "http://127.0.0.1:8000/health"`
- UI:
  - `ls -la /var/www/portal.metapromt.ru`
  - `sudo tail -n 100 /var/log/nginx/portal.metapromt.ru.error.log`
- Postgres/AGE:
  - `docker logs --tail=200 metapromt-age`
  - `docker exec -it metapromt-age sh -lc 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB"'`
- Langfuse:
  - `cd /srv/metapromt/langfuse && docker compose ps`
  - `docker compose logs --tail=200 langfuse-web`
  - `docker compose logs --tail=200 langfuse-worker`
  - **0 traces в UI:** §5.5.1 — MinIO/S3 секреты + `--force-recreate` после правки `.env`; `EVENT_SECRET_MATCH=no` → контейнер со старым env; `docker compose logs --tail=100 langfuse-web 2>&1 | grep -iE 'Failed to upload JSON to S3|signature|otel'`; `docker exec langfuse-clickhouse-1 clickhouse-client -q 'SELECT count() FROM traces'`

