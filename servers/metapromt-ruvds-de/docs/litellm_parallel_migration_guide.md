# LiteLLM: параллельная миграция на новую версию (blue-green) — ruvds-de

> **Назначение документа.** Пошаговый план установки новой версии LiteLLM **параллельно**
> с текущей, переноса на неё всех данных, бесшовного переключения трафика и последующего
> вывода старой версии из эксплуатации. Ключевое требование: **старая версия продолжает
> работать и не затрагивается вплоть до финального переключения**, после чего остаётся
> на месте как запасной путь для отката.
>
> Сервер: `ruvds-de` (`ruvds-f1bet`, `195.133.94.48`). Текущая версия LiteLLM — `1.81.1`
> (образ `ghcr.io/berriai/litellm:rollback-local`).
>
> **Связанный документ:** `metapromt_infra: servers/metapromt-ruvds-de/docs/litellm_upgrade_migration_guide.md` — описывает
> *in-place* обновление (замена тега образа на той же базе). Настоящий документ описывает
> **другую** стратегию — *параллельную* (side-by-side / blue-green), которую и запросил
> оператор. Документы дополняют друг друга; инвентаризация и карта данных совпадают.

---

## Оглавление

1. [Цель и принципы](#1-цель-и-принципы)
2. [Текущее состояние (инвентаризация)](#2-текущее-состояние-инвентаризация)
3. [Оценка ресурсов — нужно ли расширять](#3-оценка-ресурсов--нужно-ли-расширять)
4. [Карта данных: что мигрируем](#4-карта-данных-что-мигрируем)
5. [Целевая архитектура: порты и адреса](#5-целевая-архитектура-порты-и-адреса)
6. [Фазы миграции](#6-фазы-миграции)
   - [Фаза 0. Подготовка и бэкап](#фаза-0-подготовка-и-бэкап)
   - [Фаза 1. Установка новой версии параллельно](#фаза-1-установка-новой-версии-параллельно)
   - [Фаза 2. Миграция данных (клон БД)](#фаза-2-миграция-данных-клон-бд)
   - [Фаза 3. Валидация новой версии (dry-run)](#фаза-3-валидация-новой-версии-dry-run)
   - [Фаза 4. Переключение (cutover)](#фаза-4-переключение-cutover)
   - [Фаза 5. Наблюдение](#фаза-5-наблюдение)
   - [Фаза 6. Декомиссия старой версии](#фаза-6-декомиссия-старой-версии)
7. [Откат (rollback)](#7-откат-rollback)
8. [Сводный чеклист задач для агента](#8-сводный-чеклист-задач-для-агента)
9. [Риски и известные уроки](#9-риски-и-известные-уроки)

---

## 1. Цель и принципы

**Цель.** Заменить LiteLLM-прокси `rollback-local` (1.81.1) на актуальную стабильную версию,
полностью сохранив данные и не прерывая работу старой версии до момента переключения.

**Что должно быть сохранено (полный список из запроса оператора):**

- финансовые логи и затраты (`LiteLLM_SpendLogs` и агрегаты `LiteLLM_Daily*Spend`);
- все команды (`LiteLLM_TeamTable`, 13 шт.);
- все виртуальные ключи (`LiteLLM_VerificationToken`, 101 шт.);
- все модели — и из `config.yaml`, и добавленные через UI (`LiteLLM_ProxyModelTable`, 14 шт.);
- настройки и конфигурации (`config.yaml`, `.env`, записи `LiteLLM_Config`/`LiteLLM_UISettings`).

**Принципы:**

1. **Старая версия не трогается.** До финального переключения `/srv/litellm` (файлы, `.env`,
   `docker-compose.yml`, контейнер, БД `litellm_db`) не изменяется. Новая версия живёт в
   отдельном каталоге `/srv/litellm-v2` и на отдельной БД `litellm_db_v2`.
2. **Отдельные порты и адреса.** Старая — `127.0.0.1:4000`, новая — `127.0.0.1:4001`. Каждая
   доступна по своему домену/алиасу.
3. **Единственная точка сцепления версий — схема БД (Prisma-миграции).** Новая версия
   применяет свои миграции **только к клону** `litellm_db_v2`, поэтому схема боевой БД
   `litellm_db` остаётся неизменной, и старая версия в любой момент может быть перезапущена
   против неё.
4. **Откат = переключить nginx обратно.** Старый контейнер и старая БД остаются на месте
   до конца процедуры; возврат на старую версию — это смена одного upstream в nginx.

---

## 2. Текущее состояние (инвентаризация)

Замеры сняты с сервера **10.09.2026**.

| Компонент | Текущее значение |
|---|---|
| Сервер | `ruvds-f1bet` (`195.133.94.48`), Ubuntu, uptime 33 дня |
| CPU | 2 vCPU, load avg 0.03 |
| RAM | 3.8 GiB всего (исп. 2.2 GiB, свободно ~1.1 GiB + 1.2 GiB buff/cache) |
| Swap | 3.0 GiB (исп. 0) |
| Диск `/` | 148 GB, занято 74 GB, свободно 75 GB (50%) |
| Образ LiteLLM | `ghcr.io/berriai/litellm:rollback-local` (внутри litellm **1.81.1**) |
| Контейнер LiteLLM | `litellm-litellm-1`, 533 MiB RAM, `network_mode: host`, порт `4000` |
| n8n | `n8nio/n8n:latest`, 842 MiB RAM, `127.0.0.1:5678` |
| Redis | `litellm-redis-1` (`redis:7-alpine`), 6 MiB RAM, `127.0.0.1:6379`, `DBSIZE=0` |
| PostgreSQL | host-кластер `14/main` (НЕ в Docker), порт `5432` |
| БД LiteLLM | `litellm_db`, размер **1.86 GB** |
| Nginx | `llm.codoproject.ru:443` → `127.0.0.1:4000` (`/etc/nginx/sites-available/litellm.conf`) |

**Образы LiteLLM на сервере (локальный кэш docker):**

| Тег | Возраст | Размер | Комментарий |
|---|---|---|---|
| `rollback-local` | 7 мес. | 1.49 GB | **текущий** (1.81.1) |
| `main-stable` | **13 мес.** | 2.17 GB | устаревший кэш — перед миграцией `pull` заново |
| `main-latest` | 5 мес. | 1.89 GB | устаревший кэш |
| `latest` | 2 года | 2.3 GB | устаревший кэш |
| `<none>` (dangling) | 13 мес. | 2.18 GB | можно удалить после миграции |

> **Важно:** локальные кэши `main-stable`/`main-latest` сильно устарели. Целевой образ надо
> скачивать **на момент миграции** и, желательно, **пинить на конкретную версию** (см. Фазу 1).

**Переменные `.env` (`/srv/litellm/.env`, имена без значений):**

```
DATABASE_URL        → postgresql://plegkody:***@195.133.94.48:5432/litellm_db
LITELLM_MASTER_KEY  → (мастер-ключ)
LITELLM_JWT_SECRET  → (задан — критично для UI-сессий)
OPENAI_API_KEY      → (ключ OpenAI, для openai/* и wildcard)
REDIS_HOST=127.0.0.1
REDIS_PORT=6379
STORE_MODEL_IN_DB=True
SERVER_IP=195.133.94.48
UI_USERNAME / UI_PASSWORD
```

---

## 3. Оценка ресурсов — нужно ли расширять

**Вывод: расширять не требуется.** Диска достаточно, RAM — впритык, но допустима на время
параллельной фазы (есть 3 GiB swap как буфер). Подробная оценка:

| Ресурс | Текущее | Потребность на параллельную фазу | Вердикт |
|---|---|---|---|
| **Диск** | 75 GB свободно | клон БД ~1.9 GB + дамп ~1 GB + каталог `/srv/litellm-v2` (сотни KB) | ✅ достаточно (займёт <5 GB) |
| **RAM** | 2.2 / 3.8 GiB (своб. ~1.1 GiB) | второй LiteLLM ≈ **+0.5 GiB** → ~2.7 GiB занято | ⚠️ впритык; +3 GiB swap буфер; **мониторить** |
| **CPU** | 2 vCPU, load 0.03 | второй LiteLLM в простое ≈ 0; тестовый трафик мал | ✅ достаточно |
| **Swap** | 3.0 GiB (0 исп.) | буфер при пиках | ✅ есть |

**Рекомендации:**

- **Обязательных расширений нет.**
- **RAM — точка контроля.** Во время параллельной фазы (Фазы 1–4) следить за
  `free -h`. Если `available` падает ниже ~300 MiB и начинается своппинг — либо сократить
  параллельное окно, либо добавить RAM до 6–8 GiB (желаемое, не обязательное).
- **Очистить старые образы** перед миграцией, чтобы освободить ~4 GB и упростить `pull`:
  `docker image rm ghcr.io/berriai/litellm:latest` (2 года), dangling `<none>` (13 мес.).
  НЕ удалять `rollback-local`.

---

## 4. Карта данных: что мигрируем

**Главное: все критичные данные лежат в PostgreSQL `litellm_db`, а не в контейнере.**
Контейнер хранит только `config.yaml` (монтируется `:ro`), `.env` (env) и volume с логами.

| Данные | Хранилище | Объём / строки | Критичность |
|---|---|---|---|
| Финансовые логи (затраты) | `LiteLLM_SpendLogs` | **1.8 GB / 243 516 строк** | 🔴 КРИТИЧНО |
| Агрегаты затрат | `LiteLLM_DailyTeamSpend`, `LiteLLM_DailyUserSpend`, `LiteLLM_DailyTagSpend` | ~23 MB | 🔴 КРИТИЧНО |
| Виртуальные ключи | `LiteLLM_VerificationToken` | **101** | 🔴 КРИТИЧНО |
| Команды | `LiteLLM_TeamTable` | **13** | 🔴 КРИТИЧНО |
| Модели из UI (с ключами провайдеров) | `LiteLLM_ProxyModelTable` | **14** | 🔴 КРИТИЧНО |
| Конфиг-записи | `LiteLLM_Config` | 3 | 🟡 Важно |
| Пользователи UI | `LiteLLM_UserTable` | 3 | 🟡 Важно |
| Состояние схемы | `_prisma_migrations` | 64 | 🟡 Важно |
| Инвайты, бюджеты, теги, организации | `LiteLLM_InvitationLink` (5), `LiteLLM_BudgetTable`, `LiteLLM_TagTable`, `LiteLLM_OrganizationTable` | мелкие | 🟢 Средне |

**Команды (13):** `metapromt_ai_challenge`, `metapromt_bullead`, `metapromt_default`,
`metapromt_dev`, `metapromt_kalibri`, `metapromt_muzzone`, `metapromt_proclean`,
`metapromt_rao`, `metapromt_septolit`, `plegkody`, `plegkody_family`,
`plegkody_promautoconsult`, `plegkody_wellservis`.

**Модели из UI (14):** `deepseek-v4-flash`, `deepseek-v4-pro`, `gpt-4.1`, `gpt-5.4-mini`,
`gpt-5.4-nano`, `openrouter/google/gemini-3.5-flash`, `openrouter/z-ai/glm-5.3-flash`,
`perplexity/preset/advanced-deep-research`, `perplexity/preset/deep-research`,
`perplexity/sonar` (×2), `perplexity/sonar-pro`, `text-embedding-3-large`,
`text-embedding-3-small`.

**Что мигрируется файлами (не БД):**

| Данные | Файл |
|---|---|
| Модельный список / wildcard / роутинг / кэш | `/srv/litellm/config.yaml` |
| Секреты и подключения | `/srv/litellm/.env` |
| Compose-описание | `/srv/litellm/docker-compose.yml` |

**Что НЕ нужно переносить:**

- **Redis** — только кэш ответов и счётчики rate-limit; потеря безопасна (пересоберётся).
  У новой версии будет свой Redis (изоляция), поэтому старый не копируем вообще.
- **Volume `litellm_logs`** — операционные логи, не финансовые.

---

## 5. Целевая архитектура: порты и адреса

Blue-green. Каждый экземпляр полностью изолирован (каталог + контейнер + БД + Redis + порт).

| Компонент | **BLUE (текущая)** | **GREEN (новая)** |
|---|---|---|
| Каталог | `/srv/litellm` | `/srv/litellm-v2` |
| Образ | `rollback-local` (1.81.1) | свежий стабильный (см. Фазу 1) |
| Порт (host-сеть) | `127.0.0.1:4000` | `127.0.0.1:4001` |
| БД | `litellm_db` | `litellm_db_v2` (клон) |
| Redis | `litellm-redis-1` (`6379`) | `litellm-v2-redis` (`6378`) |
| Nginx (боевой) | `llm.codoproject.ru` → `:4000` | после cutover: `llm.codoproject.ru` → `:4001` |
| Nginx (для теста) | — | `llm-new.codoproject.ru` → `:4001` |
| SSH-туннель (локально) | `ruvdsde:4000` | `ruvdsde:4001` |

**Схема переключения (cutover).** Боевой домен `llm.codoproject.ru` указывает на внутренний
порт. Переключение = поменять `proxy_pass` с `127.0.0.1:4000` на `127.0.0.1:4001` в nginx.
Потребители (Platform backend: `LITELLM_BASE_URL=https://llm.codoproject.ru/v1`) **ничего не
меняют** — URL остаётся прежним. Откат = вернуть `proxy_pass` на `:4000`.

**Почему именно клон БД, а не общая база.** Новая версия при старте прогоняет Prisma-миграции.
Если пустить их по боевой `litellm_db`, схема изменится и старая версия (1.81.1) может перестать
читать базу — это нарушит требование «старую версию не трогать». Поэтому GREEN работает на
отдельном клоне `litellm_db_v2`, а `litellm_db` остаётся нетронутой.

---

## 6. Фазы миграции

### Фаза 0. Подготовка и бэкап

> Выполняется до любых изменений. Старая версия продолжает работать без прерываний.

**Задачи агента:**

- [ ] Проверить доступ и ресурсы: `ssh -o RequestTTY=no -o RemoteCommand=none ruvds-de "df -h /; free -h; docker ps"`.
- [ ] Создать каталог бэкапа и скопировать файлы конфигурации:
      ```bash
      BK=/srv/litellm/backups/pre-migration-$(date +%Y%m%d-%H%M)
      mkdir -p "$BK"
      cp -a /srv/litellm/config.yaml        "$BK/"
      cp -a /srv/litellm/docker-compose.yml "$BK/"
      cp -a /srv/litellm/.env               "$BK/"
      ```
- [ ] Снять дамп базы (custom + plain), через `~/.pgpass` (уже есть на сервере):
      ```bash
      PGPASSFILE=~/.pgpass pg_dump -h 127.0.0.1 -p 5432 -U plegkody -d litellm_db \
        --format=custom --file="$BK/litellm_db.dump"
      PGPASSFILE=~/.pgpass pg_dump -h 127.0.0.1 -p 5432 -U plegkody -d litellm_db \
        --format=plain --file="$BK/litellm_db.sql"
      ```
- [ ] Проверить дамп: `ls -la "$BK"`, `PGPASSFILE=~/.pgpass pg_restore --list "$BK/litellm_db.dump" | head`.
- [ ] Зафиксировать контрольные счётчики (для сверки после миграции):
      ```sql
      SELECT (SELECT count(*) FROM "LiteLLM_SpendLogs") AS spend,
             (SELECT count(*) FROM "LiteLLM_VerificationToken") AS keys,
             (SELECT count(*) FROM "LiteLLM_TeamTable") AS teams,
             (SELECT count(*) FROM "LiteLLM_ProxyModelTable") AS models;
      ```
      Ожидаемые значения на 10.09.2026: `spend=243516`, `keys=101`, `teams=13`, `models=14`.
- [ ] Проверить `LITELLM_JWT_SECRET` задан (иначе после пересоздания UI-сессии сломаются):
      ```bash
      grep -q '^LITELLM_JWT_SECRET=.\+' /srv/litellm/.env && echo OK
      ```
- [ ] Очистить устаревшие образы (НЕ трогая `rollback-local`):
      ```bash
      docker image rm ghcr.io/berriai/litellm:latest 2>/dev/null
      docker image prune -f
      ```

### Фаза 1. Установка новой версии параллельно

> Создание изолированного экземпляра GREEN. Старая версия работает и не затрагивается.

**Задачи агента:**

- [ ] Определить целевой образ. На момент миграции проверить актуальный стабильный тег в
      GHCR (`ghcr.io/berriai/litellm`) и **запинить конкретную версию** (не плавающий тег),
      например `ghcr.io/berriai/litellm:main-v<X.Y.Z>-stable`. Записать выбранный тег сюда:
      `IMAGE=ghcr.io/berriai/litellm:<ТОЧНЫЙ_ТЕГ>`.
- [ ] Создать каталог и файлы GREEN:
      ```bash
      mkdir -p /srv/litellm-v2
      cp -a /srv/litellm/config.yaml /srv/litellm-v2/config.yaml
      cp -a /srv/litellm/.env        /srv/litellm-v2/.env
      ```
- [ ] Подготовить `.env` GREEN — отредактировать **только** строки БД и Redis:
      ```
      DATABASE_URL=postgresql://plegkody:***@195.133.94.48:5432/litellm_db_v2
      REDIS_PORT=6378
      ```
      (`LITELLM_MASTER_KEY`, `LITELLM_JWT_SECRET`, `OPENAI_API_KEY` и остальное — оставить как есть,
      чтобы ключи/сессии были совместимы. JWT-секрет рекомендуется сохранить тем же — тогда UI
      будет открываться без повторного логина.)
- [ ] Написать `/srv/litellm-v2/docker-compose.yml` (отдельные: порт `4001`, Redis `6378`,
      каталог, имя проекта `litellm-v2`). См. шаблон ниже.
- [ ] Скачать свежий образ и поднять GREEN:
      ```bash
      cd /srv/litellm-v2 && docker compose pull && docker compose up -d
      ```
- [ ] Убедиться, что GREEN слушает `4001` (ожидаем `401`):
      ```bash
      curl -fsS -o /dev/null -w '%{http_code}\n' http://127.0.0.1:4001/health
      ```

**Шаблон `/srv/litellm-v2/docker-compose.yml`:**

```yaml
services:
  redis:
    image: redis:7-alpine
    container_name: litellm-v2-redis
    command: ["redis-server", "--appendonly", "yes"]
    volumes:
      - redis_data_v2:/data
    ports:
      - "127.0.0.1:6378:6379"
    restart: unless-stopped
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 30s
      timeout: 5s
      retries: 5

  litellm:
    image: ghcr.io/berriai/litellm:<ТОЧНЫЙ_ТЕГ>   # заменить на закреплённую версию
    container_name: litellm-v2-litellm
    command: ["--config", "/app/config.yaml", "--port", "4001", "--keepalive_timeout", "75"]
    env_file: .env
    volumes:
      - ./config.yaml:/app/config.yaml:ro
      - litellm_logs_v2:/app/logs
    depends_on:
      redis:
        condition: service_healthy
    restart: unless-stopped
    logging:
      driver: json-file
      options:
        max-size: "10m"
        max-file: "3"
    network_mode: host
    healthcheck:
      test: ["CMD", "curl", "-fsS", "-H", "Authorization: Bearer ${LITELLM_MASTER_KEY}", "http://localhost:4001/health"]
      interval: 30s
      timeout: 5s
      retries: 5

volumes:
  redis_data_v2:
  litellm_logs_v2:
```

> **Примечания.** `network_mode: host` обязателен (доступ к Postgres/Redis на `127.0.0.1`).
> `--port 4001` отличает GREEN от BLUE. У GREEN свои volumes (никакого пересечения со старыми).

### Фаза 2. Миграция данных (клон БД)

> Клонируем боевую базу в отдельную. Боевая `litellm_db` **не изменяется**.

**Задачи агента:**

- [ ] Создать клон базы (dump → restore, работает без остановки старого контейнера):
      ```bash
      PGPASSFILE=~/.pgpass createdb -h 127.0.0.1 -p 5432 -U plegkody -O plegkody litellm_db_v2
      PGPASSFILE=~/.pgpass pg_dump -h 127.0.0.1 -p 5432 -U plegkody -d litellm_db \
        --format=custom --no-owner | PGPASSFILE=~/.pgpass pg_restore -h 127.0.0.1 -p 5432 -U plegkody \
        -d litellm_db_v2 --no-owner --exit-on-error
      ```
      (БД ~1.86 GB, займёт ~2–3 мин.)
- [ ] Проверить клон — счётчики должны совпасть с Фазой 0:
      ```sql
      SELECT (SELECT count(*) FROM "LiteLLM_SpendLogs") AS spend,
             (SELECT count(*) FROM "LiteLLM_VerificationToken") AS keys,
             (SELECT count(*) FROM "LiteLLM_TeamTable") AS teams,
             (SELECT count(*) FROM "LiteLLM_ProxyModelTable") AS models;
      ```
      (выполнять против `litellm_db_v2`).
- [ ] Если GREEN уже запускался на пустой/черновой БД — пересоздать GREEN, чтобы миграции
      пошли по свежему клону:
      ```bash
      cd /srv/litellm-v2 && docker compose down && docker compose up -d
      ```
      и проследить за миграциями: `docker logs litellm-v2-litellm --tail 100 -f`.

> **Срок жизни клона.** Клон — это снапшот на момент Фазы 2. Пока GREEN не стал боевым,
> в него пишутся только тестовые запросы. Все «продовые» финансовые логи продолжают падать
> в `litellm_db` (BLUE). Поэтому при cutover нужна **финальная синхронизация** (см. Фазу 4).

### Фаза 3. Валидация новой версии (dry-run)

> GREEN полностью поднят на клоне, но боевой трафик всё ещё идёт на BLUE (`:4000`).
> Тестируем GREEN изолированно.

**Задачи агента:**

- [ ] Проверить `/health` на `4001` (ожидаем `401`).
- [ ] Smoke-тест chat-модели через туннель на GREEN:
      ```powershell
      # локально, туннель ruvdsde:4001 -> 127.0.0.1:4001
      $h = @{ Authorization = "Bearer <виртуальный_ключ>" }
      $b = @{ model = "gpt-4.1-mini"; messages = @(@{ role = "user"; content = "hi" }) } | ConvertTo-Json -Depth 3
      Invoke-RestMethod -Uri "http://ruvdsde:4001/v1/chat/completions" -Method Post -Body $b -ContentType "application/json" -Headers $h -TimeoutSec 30
      ```
- [ ] Smoke-тест embeddings (ранее падал на 500 из-за деградации пула — ключевая проверка):
      ```powershell
      $b = @{ model = "text-embedding-3-large"; input = "test" } | ConvertTo-Json
      $r = Invoke-RestMethod -Uri "http://ruvdsde:4001/v1/embeddings" -Method Post -Body $b -ContentType "application/json" -Headers $h -TimeoutSec 30
      "dims: $($r.data[0].embedding.Count)"   # ожидаем 3072
      ```
- [ ] Проверить DB-модели (deepseek/perplexity/openrouter) — вызвать `deepseek-v4-pro`.
- [ ] Проверить `/v1/models` — должны быть и модели из `config.yaml`, и 14 моделей из БД.
- [ ] Проверить админ-API на GREEN: `/key/list`, `/key/info` (ключи и команды на месте).
- [ ] Проверить UI GREEN (опционально): через туннель `ruvdsde:8443` (или отдельный
      server_name) — логин и список ключей/команд/логов.
- [ ] (Опционально) Завести тестовый домен GREEN `llm-new.codoproject.ru` → `:4001`:
      DNS A-запись → `195.133.94.48`, nginx vhost (копия `litellm.conf` с `proxy_pass :4001`),
      `certbot --nginx -d llm-new.codoproject.ru`.

**Критерий готовности к cutover:** chat ✅, embeddings 3072 ✅, DB-модели ✅, `/v1/models` ✅,
ключи/команды ✅. Если что-то падает — чинить на GREEN, BLUE не трогаем.

### Фаза 4. Переключение (cutover)

> Момент, когда боевой трафик переводится с BLUE на GREEN. Ниже **два варианта**:
> **A (рекомендуемый)** — короткое плановое окно, нулевая потеря данных; **B** — без даунтайма,
> но с дельта-синхронизацией.

#### Вариант A — плановое окно ~5–10 мин (рекомендуется)

1. [ ] Объявить короткое плановое окно (~5–10 мин) для потребителей LLM.
2. [ ] Заморозить запись в боевую БД — **временно остановить** BLUE:
      ```bash
      cd /srv/litellm && docker compose stop litellm
      ```
      (BLUE не удаляется и не меняется — только стоп на пару минут.)
3. [ ] Пересоздать клон из «замороженной» БД (полный снапшот без дельты):
      ```bash
      PGPASSFILE=~/.pgpass dropdb -h 127.0.0.1 -p 5432 -U plegkody litellm_db_v2
      PGPASSFILE=~/.pgpass createdb -h 127.0.0.1 -p 5432 -U plegkody -O plegkody litellm_db_v2
      PGPASSFILE=~/.pgpass pg_dump -h 127.0.0.1 -p 5432 -U plegkody -d litellm_db \
        --format=custom --no-owner | PGPASSFILE=~/.pgpass pg_restore -h 127.0.0.1 -p 5432 -U plegkody \
        -d litellm_db_v2 --no-owner --exit-on-error
      ```
4. [ ] Поднять GREEN на свежем клоне (прогонятся миграции новой версии по клону):
      ```bash
      cd /srv/litellm-v2 && docker compose down && docker compose up -d
      docker logs litellm-v2-litellm --tail 100 -f   # дождаться успешного старта + миграций
      ```
5. [ ] Повторить быстрые smoke-тесты Фазы 3 на `:4001` (health, chat, embeddings).
6. [ ] Переключить nginx: в `/etc/nginx/sites-available/litellm.conf` заменить
      `proxy_pass http://127.0.0.1:4000;` → `http://127.0.0.1:4001;` (во всех location),
      затем `nginx -t && systemctl reload nginx`.
7. [ ] Поднять BLUE обратно (теперь простаивает, запасной путь для отката):
      ```bash
      cd /srv/litellm && docker compose up -d litellm
      ```
8. [ ] Проверить боевой домен (снаружи): `https://llm.codoproject.ru/health` → `401`,
      chat-запрос через боевой ключ → ответ.
9. [ ] Сверить счётчики `litellm_db_v2`: `SpendLogs`/`VerificationToken`/`TeamTable`/
      `ProxyModelTable` = значениям до окна.

#### Вариант B — без даунтайма (дельта-синхронизация)

> Если остановка BLUE недопустима. Сложнее и с небольшим риском пропустить строку.

1. [ ] Зафиксировать точку синхронизации: `SELECT max("startTime") FROM "LiteLLM_SpendLogs"` на `litellm_db`.
2. [ ] Сделать первый перенос дельты из `litellm_db` в `litellm_db_v2` (см. SQL ниже).
3. [ ] Переключить nginx `:4000` → `:4001` (как в A.6), reload.
4. [ ] Сразу после переключения сделать **второй** перенос дельты (подхватить строки,
      записанные между первым переносом и flip'ом), перекрывая `startTime >= <точка из п.1>`.
5. [ ] Сверить счётчики.

**Дельта-перенос `LiteLLM_SpendLogs` (пример, «долить только новые» по `startTime`):**

```sql
INSERT INTO "LiteLLM_SpendLogs"
SELECT * FROM dblink('dbname=litellm_db', 'SELECT * FROM "LiteLLM_SpendLogs" WHERE "startTime" >= ''<ТОЧКА_UTC>''')
AS t(<перечислить все колонки таблицы>)
ON CONFLICT DO NOTHING;
```

> Либо проще и надёжнее — выполнить перенос коротким Python-скриптом через
> `psycopg2`/`psql` c `\copy` (двумя подключениями). Точный список колонок получить:
> `SELECT string_agg(column_name, ', ') FROM information_schema.columns WHERE table_name='LiteLLM_SpendLogs';`.
> Для малых таблиц (`VerificationToken`, `TeamTable`, `ProxyModelTable`, `Config`) — заново
> перелить полностью (`TRUNCATE` + `INSERT ... SELECT`), они мелкие и это дёшево.

### Фаза 5. Наблюдение

> GREEN в проде, BLUE простаивает на `:4000` (запасной путь). Окно наблюдения — от 24 ч до
> недели в зависимости от нагрузки.

**Задачи агента:**

- [ ] Мониторить `free -h` (RAM), `df -h /` (диск) — параллельная фаза может упираться в память.
- [ ] Проверить, что финансовые логи пишутся в GREEN (`litellm_db_v2.SpendLogs` растёт).
- [ ] Проверить отсутствие ошибок: `docker logs litellm-v2-litellm --tail 200 | grep -iE 'error|migrat'`.
- [ ] Проверить ключевые сценарии потребителей: Platform backend (чат/агенты/онбординг) работает
      через `llm.codoproject.ru` без изменений.
- [ ] Убедиться, что embeddings стабильны (не повторяется деградация пула — инцидент #184).
- [ ] **Не удалять** BLUE, его БД, бэкапы и каталог `/srv/litellm` до конца окна.

### Фаза 6. Декомиссия старой версии

> Только после подтверждённой стабильности GREEN (минимум несколько дней).

**Задачи агента:**

- [ ] Остановить BLUE (не удаляя данные):
      ```bash
      cd /srv/litellm && docker compose stop litellm
      ```
- [ ] (Через N дней) финально удалить контейнер/volume BLUE, если они больше не нужны:
      ```bash
      cd /srv/litellm && docker compose down -v   # ВНИМАНИЕ: удалит volumes redis_data + litellm_logs
      ```
      БД `litellm_db` **не удалять** до явного решения оператора (хранит финансовую историю).
- [ ] Удалить старый образ (после полной уверенности):
      ```bash
      docker image rm ghcr.io/berriai/litellm:rollback-local
      ```
- [ ] Удалить старые устаревшие теги и dangling: `docker image prune -f`.
- [ ] Убрать тестовый домен/upstream GREEN (`llm-new.codoproject.ru`), если он был временным.
- [ ] Обновить этот документ и навык `ruvds-de`: зафиксировать новую версию, порт `4001`,
      каталог `/srv/litellm-v2`, БД `litellm_db_v2`.
- [ ] (Опционально) Рассмотреть объединение каталогов: переименовать `/srv/litellm-v2` →
      `/srv/litellm` после вывода BLUE, чтобы навык остался актуальным.

---

## 7. Откат (rollback)

**До cutover (Фазы 1–3):** ничего откатывать не нужно — BLUE работал и работает. GREEN можно
просто остановить (`cd /srv/litellm-v2 && docker compose down`) и при необходимости удалить
клон `litellm_db_v2`.

**После cutover (Фаза 4+):** BLUE на месте и не был изменён — возврат = переключить nginx
обратно на `:4000`:

```bash
# вернуть proxy_pass http://127.0.0.1:4000; в /etc/nginx/sites-available/litellm.conf
nginx -t && systemctl reload nginx
```

Боевая БД `litellm_db` не подвергалась миграциям новой версии, поэтому BLUE поднимется на ней
без проблем. Если после cutover в `litellm_db` появились «пропущенные» строки (вариант B),
они остаются в BLUE-базе и не теряются при откате.

**После декомиссии (Фаза 6):** откат через восстановление БД из дампа Фазы 0
(`pg_restore` в `litellm_db`) + поднятие образа `rollback-local` (см. `litellm_upgrade_migration_guide.md`, §8).

---

## 8. Сводный чеклист задач для агента

- [ ] **Фаза 0** — бэкап файлов + дамп БД + контрольные счётчики + JWT-секрет проверен.
- [ ] **Фаза 1** — закреплён целевой тег, создан `/srv/litellm-v2` (config/.env/compose), GREEN на `:4001`.
- [ ] **Фаза 2** — создан клон `litellm_db_v2`, счётчики совпадают.
- [ ] **Фаза 3** — GREEN валидирован: chat, embeddings 3072, DB-модели, `/v1/models`, ключи/команды.
- [ ] **Фаза 4** — cutover (вариант A или B), nginx `:4001`, BLUE поднят как запасной, боевой домен проверен.
- [ ] **Фаза 5** — наблюдение: RAM/диск, рост SpendLogs в GREEN, стабильность embeddings.
- [ ] **Фаза 6** — декомиссия BLUE, очистка образов, обновление навыка `ruvds-de`.

---

## 9. Риски и известные уроки

1. **Prisma-миграции — единственная точка конфликта версий.** Поэтому GREEN работает строго на
   клоне `litellm_db_v2`, а `litellm_db` не меняется. Никогда не пускать миграции новой версии
   по боевой базе, пока BLUE должен оставаться рабочим.
2. **Healthcheck `unhealthy` — норма.** Образы LiteLLM часто не содержат `curl`, healthcheck
   в `docker ps` будет `starting`/`unhealthy`. Судить по логам и по `curl /health` (ожидаем `401`).
3. **`network_mode: host` обязателен** — контейнер ходит в Postgres/Redis на `127.0.0.1`.
4. **JWT-секрет.** Для GREEN сохранить `LITELLM_JWT_SECRET` из BLUE — тогда UI не потребует
   повторного входа. Без секрета после пересоздания UI-сессии протухают.
5. **После изменения `.env` — только `--force-recreate`/`down && up`, не `restart`.
6. **RAM впритык.** Два LiteLLM + n8n (~842 MiB) на 3.8 GiB. Мониторить `free -h`; при своппинге —
   сократить окно или добавить RAM.
7. **Старые образы в кэше неактуальны** (`main-stable` 13 мес.). Целевой образ качать на момент
   миграции и пинить конкретный тег.
8. **Не включать `--detailed_debug`** — был инцидент (16.08.2026): лог 81 G забил диск и уронил
   PostgreSQL. Ротация `max-size 10m, max-file 3` уже настроена — не убирать.
9. **Диск — инцидент переполнения.** Перед миграцией убедиться в свободном месте (`df -h /`),
   старые дампы/логи не копить.
10. **`startTime` в SpendLogs — UTC.** При сверке финансов после миграции учитывать смещение.
11. **Внешние атаки на порт 4000** (scanner-боты) — новый порт `4001` тоже должен быть закрыт
    наружу (UFW); доступ к GREEN — только через nginx/туннель. Проверить `ufw status` и не
    открывать `4001` наружу.
