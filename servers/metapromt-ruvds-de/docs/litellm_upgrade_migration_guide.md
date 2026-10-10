f # Обновление LiteLLM на ruvds-de: безопасная миграция версий

> **Назначение документа.** Пошаговая инструкция по обновлению LiteLLM с текущей версии
> (`rollback-local`, litellm 1.81.1) на актуальную стабильную (`main-stable`). Главный принцип —
> **ничего не сломать**: сначала полный бэкап и гарантированная возможность отката, потом
> изменения. Документ рассчитан на выполнение «руками» или вместе с агентом.

---

## 0. Цель и принципы

- **Цель.** Обновить LiteLLM-прокси (сервер ruvds-de, `195.133.94.48`), сохранив при этом:
  - все финансовые логи (сколько и на какую команду потрачено) — **критично**;
  - все виртуальные ключи и команды (teams);
  - все модели, включая настроенные через веб-интерфейс;
  - весь конфиг (`config.yaml`, `.env`).
- **Принцип №1 (ничего не сломать).** Перед любым изменением делаем полный бэкап всех файлов
  и базы данных. Бэкап проверяем.
- **Принцип №2 (откат).** Держим старый образ (`rollback-local`) на сервере до конца процедуры.
  Откат = восстановить базу из дампа + вернуть старый тег образа.
- **Принцип №3 (осознание риска).** Единственное место, где «конфликтуют» старая и новая
  версии, — это **схема базы данных** (Prisma-миграции). Всё остальное (config, ключи, логи)
  лежит вне контейнера и при смене образа не трогается.

---

## 1. Текущее состояние (инвентаризация)

Сервер: `ruvds-de` (`195.133.94.48`), рабочая директория `/srv/litellm`.

| Компонент | Текущее значение | Где лежит |
|---|---|---|
| Образ LiteLLM | `ghcr.io/berriai/litellm:rollback-local` | docker-compose.yml |
| Версия litellm | `1.81.1` | внутри образа |
| `network_mode` | `host` (для доступа к Postgres на localhost) | docker-compose.yml |
| Конфиг моделей | `config.yaml` (монтируется `:ro`) | `/srv/litellm/config.yaml` |
| Секреты и подключения | `.env` (`env_file`) | `/srv/litellm/.env` |
| База данных | PostgreSQL `litellm_db` (host-кластер `14/main`, НЕ в Docker) | `postgresql@14-main`, порт 5432 |
| Redis | отдельный контейнер `litellm-redis-1` | volume `redis_data` |
| Логи приложения | volume `litellm_logs` | `/app/logs` внутри контейнера |

**Уже скачанные образы на сервере** (проверено):

```
ghcr.io/berriai/litellm:rollback-local   ← текущий
ghcr.io/berriai/litellm:main-stable      ← целевой (уже скачан)
ghcr.io/berriai/litellm:main-latest
ghcr.io/berriai/litellm:latest
ghcr.io/berriai/litellm:<none>           ← dangling (можно удалить после миграции)
```

**Ключевые переменные `.env`** (имена, значения замаскированы):

```
DATABASE_URL=postgresql://plegkody:***@195.133.94.48:5432/litellm_db
LITELLM_MASTER_KEY=...
LITELLM_JWT_SECRET=...      ← важен для сессий UI (проверен — задан)
OPENAI_API_KEY=...          ← ключ OpenAI (для openai/* и wildcard-моделей)
REDIS_HOST=127.0.0.1
REDIS_PORT=6379
STORE_MODEL_IN_DB=True      ← модели можно хранить в БД (через UI)
SERVER_IP=195.133.94.48
UI_USERNAME=... / UI_PASSWORD=...
```

---

## 2. Где хранятся данные (карта данных)

**Главное: все критичные данные — в PostgreSQL `litellm_db`, а НЕ в контейнере.** Контейнер
содержит только `config.yaml` (монтируется read-only), `.env` (env-переменные) и volume с
логами. Это значит, что замена образа сама по себе данные не трогает — они переживают
пересоздание контейнера.

Таблицы базы `litellm_db` и их критичность (актуальные счётчики на 07.09.2026):

| Таблица | Строк | Что хранит | Критичность |
|---|---|---|---|
| `LiteLLM_SpendLogs` | **241 000** | Финансовые логи: каждый запрос, модель, spend, team | **КРИТИЧНО (финансы)** |
| `LiteLLM_VerificationToken` | **99** | Виртуальные ключи (в т.ч. team-ключи `metapromt_*`, `plegkody_*`) | **КРИТИЧНО** |
| `LiteLLM_TeamTable` | **13** | Команды и их суммарный spend | **КРИТИЧНО** |
| `LiteLLM_ProxyModelTable` | **14** | Модели, добавленные через UI: `deepseek-v4-pro`, `gpt-5.4-nano`, `perplexity/*`, `openrouter/*`, `text-embedding-3-large/small` и др. (несут свои провайдер-ключи) | **КРИТИЧНО** |
| `LiteLLM_Config` | 3 | Конфиг-записи в БД (`STORE_MODEL_IN_DB`) | Важно |
| `LiteLLM_UserTable` | 3 | Пользователи UI | Важно |
| `_prisma_migrations` | 88 | Состояние схемы (версии миграций) | Важно (для версий) |
| `LiteLLM_BudgetTable`, `LiteLLM_Daily*Spend`, `LiteLLM_UISettings`, `LiteLLM_AuditLog`, `LiteLLM_ErrorLogs` и пр. | — | Бюджеты, агрегаты, настройки UI, аудит | Средне |

**Что хранится НЕ в БД (файлы, нужно бэкапить отдельно):**

| Данные | Файл | Что теряется при потере |
|---|---|---|
| Модели/роутинг/настройки прокси | `config.yaml` | Модельный список, wildcard, кэш, роутинг |
| Секреты/подключения | `.env` | Мастер-ключ, JWT, DATABASE_URL, ключи провайдеров |
| Compose-описание | `docker-compose.yml` | Структура сервисов, volumes, образ |

**Что НЕ нужно переносить/бэкапить критично:**

- **Redis** (`litellm-redis-1`): хранит только кэш ответов LLM и счётчики rate-limit.
  Потеря Redis-данных безопасна — кэш пересоберётся, лимиты пересчитаются заново.
- **Volume `litellm_logs`**: операционные логи приложения (не финансовые). Можно не бэкапить.

---

## 3. Откуда берётся риск конфликта версий

Единственная точка сцепления старой и новой версии — **схема базы данных**.

- LiteLLM использует Prisma. При старте нового образа прогоняются pending-миграции из
  `_prisma_migrations` по **той же** базе `litellm_db`.
- Миграции могут добавлять/менять таблицы и колонки. Если после этого попытаться запустить
  **старый** образ, его Prisma может не понять новую схему (или наоборот).
- **Вывод:** откат версии без восстановления базы может быть несовместим. Поэтому обязательный
  бэкап БД — это и есть «точка возврата», которая гарантирует откат в любой ситуации.

Других конфликтов нет: образ не «ставится поверх» файлов — `config.yaml` монтируется `:ro`,
`.env` передаётся как переменные, база — внешняя. Старый образ остаётся в локальном registry
и не мешает новому.

---

## 4. Выбор стратегии обновления

| Стратегия | Суть | Плюсы | Минусы |
|---|---|---|---|
| **A. In-place с полным бэкапом (рекомендуемая)** | Меняем тег образа на той же базе, предварительно сняв полный дамп | Просто, быстро, downtime ~1–2 мин, откат через восстановление дампа | На время миграции прокси недоступен |
| B. Side-by-side на копии БД | Клонируем `litellm_db` → `litellm_db_v2`, новую версию поднимаем на копии, тестируем, потом переключаем | Старая БД вообще не трогается, можно долго тестировать | Сложно; spend-логи за время теста уйдут в копию и их придётся переносить/терять; двойная точка отказа |

**Рекомендация:** стратегия **A**. Для LiteLLM (прокси без длинных транзакций) короткий
даунтайм некритичен, а полный дамп `litellm_db` (241k строк) снимается и восстанавливается
за минуты. Стратегия B нужна только если планируется долгая ручная проверка новой версии.

---

## 5. Шаг 0 — Бэкап (ОБЯЗАТЕЛЬНО, не пропускать)

### 5.1 Создать каталог бэкапа и скопировать файлы

```bash
# Переменная с датой бэкапа (одна на всю процедуру)
BK=/srv/litellm/backups/pre-upgrade-$(date +%Y%m%d-%H%M)
mkdir -p "$BK"

# Файлы конфигурации
cp -a /srv/litellm/config.yaml        "$BK/"
cp -a /srv/litellm/docker-compose.yml "$BK/"
cp -a /srv/litellm/.env               "$BK/"

ls -la "$BK"
```

### 5.2 Снять дамп базы `litellm_db`

Требуется `.pgpass` (создаётся один раз; на сервере уже есть):

```bash
# Если .pgpass ещё нет — создать (пароль БД внутри):
# echo '127.0.0.1:5432:litellm_db:plegkody:<ПАРОЛЬ>' > ~/.pgpass && chmod 600 ~/.pgpass

# Кастомный (бинарный) формат — рекомендуется, поддерживает выборочное восстановление
PGPASSFILE=~/.pgpass pg_dump -h 127.0.0.1 -p 5432 -U plegkody -d litellm_db \
  --format=custom --file="$BK/litellm_db.dump"

# Дублирующий plain-SQL дамп — удобен для ручной проверки/частичного восстановления
PGPASSFILE=~/.pgpass pg_dump -h 127.0.0.1 -p 5432 -U plegkody -d litellm_db \
  --format=plain --file="$BK/litellm_db.sql"
```

### 5.3 Проверить бэкап

```bash
# Размеры должны быть ненулевыми; dump — валидный (не пустой)
ls -la "$BK"
# Проверить целостность кастомного дампа (список объектов):
PGPASSFILE=~/.pgpass pg_restore --list "$BK/litellm_db.dump" | head -20
# Контрольная цифра: число строк в ключевой таблице в дампе
grep -c 'COPY public."LiteLLM_SpendLogs"' "$BK/litellm_db.sql"   # должно быть >= 1
```

### 5.4 Проверить JWT secret (перед пересозданием контейнера)

```bash
grep -q '^LITELLM_JWT_SECRET=.\+' /srv/litellm/.env && echo "JWT_SECRET OK" || echo "JWT_SECRET MISSING"
```

Без `LITELLM_JWT_SECRET` после пересоздания сгенерируется новый секрет, и все UI-сессии
станут невалидными («Key is blocked»). На текущем сервере секрет задан — оставляем как есть.

---

## 6. Шаг 1 — Обновление образа

### 6.1 Изменить тег образа в `docker-compose.yml`

В `/srv/litellm/docker-compose.yml` заменить одну строку:

```yaml
# было:
    image: ghcr.io/berriai/litellm:rollback-local
# стало:
    image: ghcr.io/berriai/litellm:main-stable
```

**Всё остальное (volumes, env_file, network_mode: host, command, healthcheck) НЕ менять.**

### 6.2 Скачать свежий образ (обновить уже скачанный тег)

```bash
cd /srv/litellm
docker compose pull litellm
```

### 6.3 Пересоздать контейнер

```bash
cd /srv/litellm
docker compose up -d --force-recreate litellm
```

**Важно:** использовать `--force-recreate` (а не `restart`), чтобы применились изменения
образа. При первом старте нового образа прогонятся Prisma-миграции — это нормально, займёт
несколько секунд.

### 6.4 Следить за стартом и миграциями

```bash
docker logs litellm-litellm-1 --tail 80 -f
```

Ждать появления признаков успешного старта (запуск proxy на порту 4000). Отдельно проверить,
что нет ошибок миграций:

```bash
docker logs litellm-litellm-1 --tail 200 2>&1 | grep -iE 'migrat|error|prisma' | tail -30
```

---

## 7. Шаг 2 — Проверка после миграции (smoke-тесты)

> Не полагаться на `docker ps` → healthcheck: статус «unhealthy» для этого контейнера —
> норма (в образе нет `curl`), он не означает сбой.

```bash
# 7.1 API жив (ожидаем 401 = работает, требует авторизацию)
curl -fsS -o /dev/null -w '%{http_code}\n' http://127.0.0.1:4000/health
```

Со стороны рабочей станции (через Nginx, тем же ключом что в проде):

```powershell
# 7.2 Chat completions (должно вернуть ответ)
$h = @{ Authorization = "Bearer sk-gd6yVGtuQvvkWxLq1c0T2A" }
$b = @{ model = "gpt-4.1-mini"; messages = @(@{ role = "user"; content = "hi" }) } | ConvertTo-Json -Depth 3
Invoke-RestMethod -Uri "https://llm.codoproject.ru/v1/chat/completions" -Method Post -Body $b -ContentType "application/json" -Headers $h -TimeoutSec 20

# 7.3 Embeddings (ключевой тест — ранее падал с 500)
$b = @{ model = "text-embedding-3-large"; input = "test" } | ConvertTo-Json
$r = Invoke-RestMethod -Uri "https://llm.codoproject.ru/v1/embeddings" -Method Post -Body $b -ContentType "application/json" -Headers $h -TimeoutSec 20
"dims: $($r.data[0].embedding.Count)"   # ожидаем 3072

# 7.4 Список моделей (должны быть и config.yaml, и DB-модели)
Invoke-RestMethod -Uri "https://llm.codoproject.ru/v1/models" -Method Get -Headers $h -TimeoutSec 20

# 7.5 Админ-API: ключи и команды на месте
$mh = @{ Authorization = "Bearer <LITELLM_MASTER_KEY из .env>" }
Invoke-RestMethod -Uri "http://ruvdsde:4000/key/list" -Method Get -Headers $mh -TimeoutSec 20
```

### 7.6 Проверка, что данные в БД не пострадали

```bash
# Число строк в критичных таблицах должно совпасть с цифрами из §2
PGPASSFILE=~/.pgpass psql -h 127.0.0.1 -p 5432 -U plegkody -d litellm_db -t -A -c \
  'SELECT (SELECT count(*) FROM "LiteLLM_SpendLogs") AS spend,
          (SELECT count(*) FROM "LiteLLM_VerificationToken") AS keys,
          (SELECT count(*) FROM "LiteLLM_TeamTable") AS teams,
          (SELECT count(*) FROM "LiteLLM_ProxyModelTable") AS models;'
```

### 7.7 Проверка, что DB-модели загрузились (deepseek/perplexity/openrouter)

Вызвать одну из DB-моделей, например `deepseek-v4-pro` (если она активно используется) —
аналогично 7.2 с `model = "deepseek-v4-pro"`. Если такие модели падают — смотреть, что их
`litellm_params` корректно подхватились из БД (провайдер-ключи живут там).

---

## 8. Шаг 3 — Откат (rollback), если миграция не удалась

Выполнять только если новый образ не заработал после разумного времени (миграции валятся,
модели не отвечают, провайдеры падают массово).

### 8.1 Остановить контейнер (освободить соединения к БД)

```bash
cd /srv/litellm
docker compose stop litellm
```

### 8.2 Восстановить базу из дампа

```bash
# (каталог бэкапа — из §5, подставить реальный путь)
BK=/srv/litellm/backups/pre-upgrade-<дата-время>

# Пересоздать базу начисто (требует отсутствия активных соединений)
PGPASSFILE=~/.pgpass psql -h 127.0.0.1 -p 5432 -U plegkody -d postgres -c 'DROP DATABASE litellm_db;'
PGPASSFILE=~/.pgpass psql -h 127.0.0.1 -p 5432 -U plegkody -d postgres -c 'CREATE DATABASE litellm_db OWNER plegkody;'

# Восстановить из кастомного дампа
PGPASSFILE=~/.pgpass pg_restore -h 127.0.0.1 -p 5432 -U plegkody -d litellm_db \
  --no-owner --exit-on-error "$BK/litellm_db.dump"
```

Альтернатива (из plain-SQL дампа):

```bash
PGPASSFILE=~/.pgpass psql -h 127.0.0.1 -p 5432 -U plegkody -d litellm_db \
  -v ON_ERROR_STOP=1 -f "$BK/litellm_db.sql"
```

### 8.3 Вернуть старый тег образа и поднять контейнер

```bash
# В docker-compose.yml вернуть: image: ghcr.io/berriai/litellm:rollback-local
cd /srv/litellm
docker compose up -d --force-recreate litellm
```

### 8.4 Повторить smoke-тесты из §7

Убедиться, что chat + embeddings + ключи + команды снова на месте, и финансы (`SpendLogs`)
совпадают с состоянием до миграции.

---

## 9. Очистка после успешного обновления

- **НЕ удалять** каталог бэкапа сразу — держать минимум несколько дней стабильной работы.
- **НЕ удалять** старый образ `rollback-local` до полной уверенности (он — запасной путь).
  После подтверждённой стабильности можно удалить: `docker image rm ghcr.io/berriai/litellm:rollback-local`.
- Dangling-образ `<none>` можно удалить сразу: `docker image prune -f`.
- Не включать `--detailed_debug` (риск переполнения диска логами — был инцидент 16.08.2026).

---

## 10. Чеклист

- [ ] §5.1 — скопированы `config.yaml`, `docker-compose.yml`, `.env`
- [ ] §5.2 — снят дамп `litellm_db.dump` (+ `litellm_db.sql`)
- [ ] §5.3 — дамп проверен (`pg_restore --list`, размеры)
- [ ] §5.4 — `LITELLM_JWT_SECRET` задан
- [ ] §6.1 — заменён тег образа на `main-stable`
- [ ] §6.2 — `docker compose pull litellm`
- [ ] §6.3 — `up -d --force-recreate litellm`
- [ ] §6.4 — в логах нет ошибок миграций
- [ ] §7.1–7.5 — `/health`, chat, embeddings (3072), `/v1/models`, `/key/list`
- [ ] §7.6 — счётчики строк `SpendLogs`/`VerificationToken`/`TeamTable`/`ProxyModelTable` не изменились
- [ ] §7.7 — DB-модели (deepseek/perplexity/openrouter) отвечают
- [ ] §8 — (только при неудаче) откат пройден и проверен

---

## 11. Замечания и известные риски

1. **Healthcheck «unhealthy» — норма.** Образ `rollback-local` не содержит `curl`, поэтому
   healthcheck всегда `starting`/`unhealthy`. Не считайте это сбоем; смотрите логи.
2. **`network_mode: host` обязателен.** Контейнер обращается к Postgres и Redis на
   `127.0.0.1`. Не убирайте этот параметр при редактировании compose-файла.
3. **`STORE_MODEL_IN_DB=True`.** Часть моделей (deepseek, perplexity, openrouter, embeddings)
   хранится в БД (`LiteLLM_ProxyModelTable`) и несёт свои провайдер-ключи. Именно поэтому базу
   бэкапить обязательно — потеря этих строк = потеря доступа к этим провайдерам.
4. **Смена схемы необратима без дампа.** После успешных Prisma-миграций новой версии откат к
   старому образу без восстановления дампа может не заработать. Держите дамп до конца.
5. **Связь с инцидентом #184.** Причина недавнего падения embedding — деградация connection
   pool в `rollback-local` (1.81.1) после длительного аптайма. Обновление на `main-stable` —
   долгосрочный фикс; дополнительно стоит добавить `cooldown_time: 30` в `router_settings`
   (config.yaml) и cron-проверку `/v1/embeddings` (см. задачу #184).
6. **Даты/таймзона.** `startTime` в `LiteLLM_SpendLogs` хранится в UTC — при сверке финансовых
   отчётов после миграции учитывать смещение.
