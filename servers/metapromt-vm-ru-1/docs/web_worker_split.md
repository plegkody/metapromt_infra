# Разделение web / worker (масштабирование backend без «заморозки»)

Документ описывает продуктивную конфигурацию, в которой backend разделён на два типа
процессов: **web-tier** (обслуживает HTTP, масштабируется несколькими воркерами) и
**worker-tier** (единственный процесс с фоновыми службами). Мотивация и дизайн:
`docs/dev/perf_nonblocking_background_and_worker_split.md`.

## Зачем

Раньше backend запускался одним процессом uvicorn, и фоновые службы (RetailCRM
WS-супервизор, отправка исходящих) выполнялись в нём же. Долгая синхронная работа
(цикл LLM бота, `httpx.post`) блокировала event loop и «вешала» весь портал.

Решение:
- фоновые блокирующие операции вынесены в потоки (не блокируют event loop);
- фоновые «producer»-службы вынесены в отдельный процесс (`metapromt-worker`), а web
  можно масштабировать несколькими воркерами.

## Предпосылки (ОБЯЗАТЕЛЬНО при `--workers > 1`)

- **`REALTIME_EVENT_BUS=postgres`** в `be/.env` — realtime (SSE) fan-out между web-воркерами
  через Postgres LISTEN/NOTIFY. Без этого SSE-клиент на одном воркере не увидит события,
  опубликованные на другом. См. `backend_env_permissions_and_migrations.md`.
- **`RUN_BACKGROUND_WORKERS=false`** для web-tier — чтобы фоновые службы НЕ стартовали в
  каждом web-воркере (иначе дублирование опроса/подписок). Их запускает worker-tier.

## Текущее состояние на проде (2026-07-04)

Split **включён**. `metapromt-api` — `uvicorn --workers 3`, `RUN_BACKGROUND_WORKERS=false`, пул БД включён
(drop-in). `metapromt-worker` — active и enabled (автозапуск при загрузке), крутит RetailCRM
WS-супервизор + outbound-воркер. `REALTIME_EVENT_BUS=postgres` в `be/.env`.

Проверка после активации: `/health` = ok; web-воркеры логируют «Background workers disabled
(RUN_BACKGROUND_WORKERS=false)»; лог worker — «Background worker process started» без ошибок.

> **Про деплой-хук.** На проде `git pull` в этом репозитории запускает git-хук `post-merge`, который
> автоматически выполняет `deploy_after_pull.sh`. Скрипт **выборочно** пересобирает/перезапускает только то,
> что реально изменилось (см. `docs/dev/deploy_selective_restart.md`): при изменении `be/src/**` — рестарт
> `metapromt-api` и `metapromt-worker` (в split-режиме), при изменении UI — только пересборка, docs-only —
> ничего. Отдельно запускать деплой-скрипт после `git pull` не нужно.

## Переключение режима одной командой (рекомендуется)

Весь режим (split vs combined) управляется ИЗ ОДНОГО МЕСТА — скриптом
`scripts/worker_split.sh`. Он сам создаёт/удаляет systemd drop-in для API и отдельный
worker-юнит. Руками править `.env` или юниты не нужно.

```bash
cd /srv/metapromt/repos/metapromt_platform

# Включить split (web = uvicorn --workers 3 + RUN_BACKGROUND_WORKERS=false + пул БД;
# отдельный процесс metapromt-worker крутит фоновые службы):
scripts/worker_split.sh enable
# число web-воркеров можно задать: WEB_WORKERS=2 scripts/worker_split.sh enable

# Показать текущий режим и состояние сервисов:
scripts/worker_split.sh status
```

### Откат (rollback) — тоже одна команда

```bash
scripts/worker_split.sh disable
```

`disable` удаляет drop-in и worker-юнит, перезапускает `metapromt-api` в **комбинированном**
режиме (один процесс, фоновые службы внутри него) и **не трогает код приложения**. То есть если
после `enable` что-то пойдёт не так — один `disable` возвращает всё в прежнее состояние.
Никаких ручных правок и «где-то поменять обратно» — состояние определяется наличием одного
drop-in файла, которым управляет скрипт.

**Единственная предпосылка** (проверяется автоматически): в `be/.env` должно быть
`REALTIME_EVENT_BUS=postgres` (уже установлено на проде) — иначе при нескольких web-воркерах
realtime/SSE не будет доходить до клиентов.

---

## Что именно делает `enable` (для справки, руками выполнять не нужно)

### Drop-in для web-tier `metapromt-api.service`

Скрипт создаёт `/etc/systemd/system/metapromt-api.service.d/split.conf` (переопределяет
`ExecStart` на несколько воркеров и включает нужные переменные — базовый юнит не редактируется):

```ini
[Service]
Environment=RUN_BACKGROUND_WORKERS=false
Environment=POSTGRES_USE_CONNECTION_POOL=true
ExecStart=
ExecStart=/srv/metapromt/repos/metapromt_platform/.venv/bin/uvicorn src.main:app \
  --host 127.0.0.1 --port 8000 --workers 3
```

### Worker-tier `metapromt-worker.service`

Скрипт создаёт и запускает юнит (ровно один экземпляр на развёртывание):

```ini
[Service]
User=www-data
WorkingDirectory=/srv/metapromt/repos/metapromt_platform/be
EnvironmentFile=/srv/metapromt/repos/metapromt_platform/be/.env
# Worker всегда запускает фоновые службы, независимо от RUN_BACKGROUND_WORKERS.
ExecStart=/srv/metapromt/repos/metapromt_platform/.venv/bin/python -m src.worker_main
Restart=always
RestartSec=3
```

## Пул соединений к БД

Пул включается автоматически drop-in-ом (`POSTGRES_USE_CONNECTION_POOL=true`) вместе со split,
чтобы при нескольких web-воркерах не упереться в `max_connections`. Итоговый максимум коннектов ≈
`(число web-воркеров + worker) × POSTGRES_POOL_MAX` (по умолчанию `POSTGRES_POOL_MAX=10`), т.е.
≈ 40 при 3 web + 1 worker — ниже серверного `max_connections=100`. Тонкая настройка (если нужно):
`POSTGRES_POOL_MIN` / `POSTGRES_POOL_MAX` в `be/.env`.

## Деплой

`scripts/deploy_after_pull.sh` перезапускает `metapromt-api` и `metapromt-worker`
(worker — если unit провижинен; иначе выводит предупреждение) **только когда изменился
`be/src/**`** (или зависимости/миграции). При чисто UI- или docs-изменениях рестарт не
происходит. Подробности: `docs/dev/deploy_selective_restart.md`.

## Проверка

```bash
systemctl status metapromt-api --no-pager
systemctl status metapromt-worker --no-pager
journalctl -u metapromt-worker -n 50 --no-pager   # "Background worker process started"
curl -s http://127.0.0.1:8000/health              # {"status":"ok"}
```

- Логи RetailCRM WS-супервизора и outbound-воркера должны быть в `metapromt-worker`,
  а НЕ в `metapromt-api`.
- Отправка сообщений ботом в RetailCRM и realtime-обновления в UI должны работать.
