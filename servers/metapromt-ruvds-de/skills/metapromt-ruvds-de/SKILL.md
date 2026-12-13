---
name: metapromt-ruvds-de
description: Connect to the MetaPromt Germany helper server `ruvds-de` (registry key `metapromt-ruvds-de`, ssh alias `ruvds-de`, host 195.133.94.48, root) — LiteLLM + Redis + n8n via Docker, Telegram Proxy gateway. Use when the user asks to check/restart/manage LiteLLM or the Telegram Proxy (tg-gateway), add a bot/token to the Telegram Proxy, deploy/update tg-proxy, run opencode remotely on the server, check server health/resources, or connect to the ruvds-de / RUVDS Germany server. Authoritative content lives in the metapromt_infra repo (D:\DEV\metapromt_infra\servers\metapromt-ruvds-de\).
compatibility: opencode
---

# metapromt-ruvds-de — RUVDS Germany Server (LiteLLM)

> **Canonical location:** `D:\DEV\metapromt_infra\servers\metapromt-ruvds-de\`
> (server card `server.md`, this skill, scripts). Authoritative here; loaded directly
> via `skills.paths` in `~/.config/opencode/opencode.jsonc`.
>
> **Registry key:** `metapromt-ruvds-de` in `~/.config/opencode/servers.yaml`
> (aliases: `ruvds-de`, `metapromt.ruvds-de`).
>
> **Connection parameters & secrets** live in the git-ignored
> `D:\DEV\metapromt_infra\secrets\metapromt-ruvds-de.env` (LITELLM_MASTER_KEY,
> LITELLM_PG_PASSWORD, DB URL, SSH). Never hardcode values — read them from there.
> `{{LITELLM_MASTER_KEY}}` / `{{LITELLM_PG_PASSWORD}}` placeholders below resolve to
> that file.

## Server Info

| Параметр | Значение |
|---|---|
| **Hostname** | `ruvds-f1bet` |
| **IP** | `195.133.94.48` |
| **User** | `root` |
| **SSH Key** | `~/.ssh/plegkody` |
| **SSH Host alias** | `ruvds-de` |
| **OS** | Ubuntu (systemd) |
| **Working dir** | `/srv` |

## SSH Config (из `~/.ssh/config`)

```
Host ruvds-de
    HostName 195.133.94.48
    User root
    Port 22
    IdentityFile ~/.ssh/plegkody
    IdentitiesOnly yes
    AddKeysToAgent yes
    ServerAliveInterval 60
    ServerAliveCountMax 3
    RemoteCommand cd /srv && bash
    RequestTTY yes
```

## Особенности подключения

- В SSH-конфиге задан `RemoteCommand cd /srv && bash` и `RequestTTY yes` — при обычном `ssh ruvds-de` сразу открывается bash в `/srv`.
- Для выполнения одиночных команд (неинтерактивно) нужно отключать RemoteCommand: `ssh -A -o RemoteCommand=none ruvds-de "команда"`.
- `-A` включает agent forwarding для доступа к GitHub и другим хостам.

## Подключение (PowerShell)

```powershell
# Интерактивная сессия (bash в /srv)
ssh ruvds-de

# Одиночная команда
ssh -A -o RemoteCommand=none ruvds-de "hostname; docker ps"
```

## Hosts-файл (обязательно)

Для работы туннеля с осмысленным именем `ruvdsde` нужна запись в hosts-файле Windows:

```
127.0.0.1 ruvdsde
```

Файл: `C:\Windows\System32\drivers\etc\hosts` (требует прав администратора).

## SSH-канал / туннель (по умолчанию, глобальный навык `ssh-channel`)

Туннель к ruvds-de теперь поднимается **глобальным механизмом канала** (навык
`ssh-channel`), а не разовым окном PowerShell. Канал — это **один** постоянный
`ssh -N -L` процесс, через который идёт вся работа (SSH и сервисные порты);
поднимается идемпотентно, состояние — в `~/.config/opencode/channels/`.

```powershell
$CH = "C:\Users\plegk\.config\opencode\skill\ssh-channel\channel.py"
python $CH ensure metapromt-ruvds-de       # идемпотентно: поднят => no-op
python $CH status metapromt-ruvds-de       # порты/pid/статус
```

После этого сервер доступен «как локальный» под именем `metapromt-ruvds-de`
(логический ключ реестра; SSH-порт канала — `22024`):

```powershell
ssh metapromt-ruvds-de "docker ps"          # SSH через канал (один TCP к серверу)
```

> Совместимость: старый hosts-алиас `ruvdsde` (запись `127.0.0.1 ruvdsde`) и
> `metapromt-ruvds-de` резолвятся в один и тот же `127.0.0.1`, а канал
> пробрасывает те же порты (`4000/8443/5678/15432`) — поэтому прежние ссылки
> вида `http://ruvdsde:4000` продолжают работать через канал.

### Что пробрасывается

| Локальный порт | Серверный порт | Сервис | Доступ через |
|---|---|---|---|
| `8443` | `443` | Nginx HTTPS | `https://metapromt-ruvds-de:8443/ui` (или `ruvdsde:8443`, LiteLLM Admin UI) |
| `4000` | `4000` | LiteLLM HTTP | `http://metapromt-ruvds-de:4000` (API напрямую) |
| `5678` | `5678` | n8n | `http://metapromt-ruvds-de:5678` |
| `15432` | `5432` | PostgreSQL | `metapromt-ruvds-de:15432` (pgAdmin / psql) |

### Одноразовый туннель (fallback, если канал поднять нельзя)

```powershell
# Запускать только через desktop-commander_start_process (managed), НЕ через
# агентский Start-Process — иначе терминал агента зависнет на handles.
ssh -N -o RequestTTY=no -o RemoteCommand=none -L 8443:127.0.0.1:443 -L 4000:127.0.0.1:4000 -L 5678:127.0.0.1:5678 -L 15432:127.0.0.1:5432 ruvds-de
```

### Обязательно перед прогонами с реальными LLM (онбординг / eval / отладка агента)

Локальная среда разработки не достучается до LiteLLM напрямую: `https://llm.codoproject.ru:443`
(195.133.94.48) блокируется на сетевом пути (порт 22/SSH работает, порт 443 — таймаут, при том что
сам LiteLLM на сервере здоров). Поэтому любой прогон, которому нужны реальные LLM-вызовы, должен
идти через SSH-канал до LiteLLM на порту 4000 — через hosts-алиас `metapromt-ruvds-de`
(совместимо: `ruvdsde` резолвится в тот же `127.0.0.1`), не по IP.

**Порядок перед стартом прогона с LLM:**

1. **Поднять канал** (идемпотентно; см. раздел «SSH-канал / туннель» выше):
   ```powershell
   python "C:\Users\plegk\.config\opencode\skill\ssh-channel\channel.py" ensure metapromt-ruvds-de
   ```
2. **Проверить, что LiteLLM отвечает через канал** (ожидается `401`):
   ```powershell
   curl.exe -s -m 8 -o NUL -w "%{http_code}" http://metapromt-ruvds-de:4000/health
   ```
3. **Направить бэкенд на канал**: при запуске uvicorn задать
   `LITELLM_BASE_URL=http://metapromt-ruvds-de:4000/v1` (иначе бэкенд возьмёт `https://llm.codoproject.ru/v1`
   из `.env` и упадёт по таймауту).
4. **Только после** подтверждения `401` на шаге 2 — запускать прогон с реальными LLM.

## Health Check (авто-диагностика сервера)

**При загрузке навыка агент должен запустить авто-проверку здоровья сервера** — один
скрипт проверяет всё сразу и рендерит цветной отчёт (аналог `metapromt-monitor`, но для
ruvds-de). Одна команда, без промежуточных JSON-файлов:

```powershell
python "D:\DEV\metapromt_infra\servers\metapromt-ruvds-de\skills\metapromt-ruvds-de\scripts\health_check.py"
```

Скрипт сам: подключается по SSH → гоняет на сервере base64-коллектор на python3 →
собирает JSON → рендерит цветной отчёт локально.

**Что проверяется:**
- **Ресурсы**: CPU, память, диск `/`, swap (пороги как у metapromt-monitor: CPU/Mem 60/85, Disk 50/80, Swap 10/50).
- **Файрвол UFW**: `active` — зелёный, `inactive` — красный (порты открыты наружу!).
- **Boot-hook ISPmanager** (`/etc/network/if-up.d/ispmgrfw`): если снова исполняемый — красный (затрёт UFW при ребуте); отключён — зелёный.
- **Конфликт ISPmanager**: `Firewall iptables` в `ispmgr.conf` — жёлтый (инертен, пока hook отключён).
- **Порты 4000/5432** слушают на `0.0.0.0` — жёлтый (защищены только пока UFW активен).
- **Docker-контейнеры** (litellm, redis, n8n) и **системные сервисы** (nginx, postgresql, telegram-gateway, fail2ban).
- **fail2ban**: число забаненных IP.
- **Известный ложный срабатывание**: контейнер `litellm-litellm-1` всегда `unhealthy` (в образе нет curl) — это НЕ проблема.

## Структура сервера

```
/srv/
├── litellm/                    # LiteLLM (LLM proxy/роутер)
│   ├── docker-compose.yml      # Compose-конфиг: litellm + redis
│   ├── config.yaml             # LiteLLM-конфиг (модели, ключи, роутинг)
│   ├── .env                    # Секреты (LITELLM_MASTER_KEY, DB, провайдеры)
│   ├── backup_config_20250816.yaml
│   └── docker-compose.yml.backup
├── docker-compose.yml          # (если есть) дополнительные сервисы
└── ...
```

## Docker-сервисы

| Контейнер | Образ | Порты | Описание |
|---|---|---|---|
| `litellm-litellm-1` | `ghcr.io/berriai/litellm:rollback-local` | `0.0.0.0:4000` (закрыт UFW, доступ через Nginx `llm.codoproject.ru:443`) | LiteLLM proxy |
| `litellm-redis-1` | `redis:7-alpine` | `127.0.0.1:6379` | Redis для LiteLLM |
| `n8n` | `n8nio/n8n:latest` | `127.0.0.1:5678` | n8n automation |

LiteLLM использует `network_mode: host` — слушает порт 4000 напрямую на хосте, не через Docker port mapping.

## Управление LiteLLM

### Статус

```bash
ssh -A -o RemoteCommand=none ruvds-de "docker ps --format 'table {{.Names}}\t{{.Image}}\t{{.Status}}\t{{.Ports}}' | grep -E 'NAMES|litellm|redis|n8n'"
```

### Перезагрузка

```bash
ssh -A -o RemoteCommand=none ruvds-de "cd /srv/litellm && docker compose restart && docker compose ps"
```

### Пересоздание (после изменения .env / config.yaml)

```bash
ssh -A -o RemoteCommand=none ruvds-de "cd /srv/litellm && docker compose up -d --force-recreate litellm"
```

### Полный перезапуск стека

```bash
ssh -A -o RemoteCommand=none ruvds-de "cd /srv/litellm && docker compose down && docker compose up -d"
```

### Логи

```bash
# Последние 50 строк
ssh -A -o RemoteCommand=none ruvds-de "docker logs litellm-litellm-1 --tail 50"

# Следить в реальном времени
ssh -A -o RemoteCommand=none ruvds-de "docker logs litellm-litellm-1 --tail 50 -f"
```

### Детальный лог (`--detailed_debug`) — только временно (HARD RULE)

**По умолчанию LiteLLM работает в стандартном режиме БЕЗ `--detailed_debug`** (16.08.2026). В команде запуска в `docker-compose.yml` оставлен только `--config /app/config.yaml --keepalive_timeout 75`. Ротация stdout-лога: `max-size 10m, max-file 3`.

**Почему нельзя держать `--detailed_debug` постоянно:** он включает DEBUG-уровень, и LiteLLM пишет ~130 отладочных строк на каждый запрос (auth-кэш, роутинг, http-парсинг, срок токена, vector store). Нагрузка ~1.6 G/день; исторически так накопилось **81 G за ~7 недель** и забило диск `/dev/sda1` на 100% → упал PostgreSQL. С ростом объёма трафика риск только растёт.

**Когда включать (только одно из двух):**
1. Пользователь явно попросил «детально проанализировать/разобрать» что-то через навык ruvds-de.
2. Стандартных логов недостаточно, чтобы найти корневую причину ошибки — и только после неудачи обычной диагностики.

**Обязательная процедура:**

1. **Предупредить явно перед включением** (или запросить подтверждение), например: «Включаю `--detailed_debug` на короткий период для диагностики, потом отключу». Если это из-за нерешённой ошибки — предложить: «Давай включим детальный лог, если стандартным не нашли причину».
2. Включить — добавить флаг в команду и пересоздать:
   ```bash
   # в /srv/litellm/docker-compose.yml:
   #   command: ["--config", "/app/config.yaml", "--detailed_debug", "--keepalive_timeout", "75"]
   ssh -A -o RemoteCommand=none ruvds-de "cd /srv/litellm && docker compose up -d --force-recreate litellm"
   ```
3. Собрать нужные логи (`docker logs litellm-litellm-1 --tail N`, см. выше).
4. **ОБЯЗАТЕЛЬНО отключить сразу после анализа** — убрать флаг и снова `--force-recreate`. Не оставлять включённым, иначе накапливаются гигабайты и снова есть риск переполнения диска.

### Проверка health (внутри контейнера)

```bash
ssh -A -o RemoteCommand=none ruvds-de "docker exec litellm-litellm-1 env | grep LITELLM_MASTER_KEY"
```

Healthcheck использует `curl` внутри контейнера, но образ `rollback-local` не содержит `curl` — поэтому статус healthcheck всегда `starting` или `unhealthy`. Это не влияет на работу LiteLLM.

### Проверка API с хоста

```bash
ssh -A -o RemoteCommand=none ruvds-de "curl -fsS http://127.0.0.1:4000/health"
# Ожидается: 401 (требует авторизацию — API работает)
```

## Конфигурация LiteLLM

### docker-compose.yml (`/srv/litellm/docker-compose.yml`)

- **litellm**: `network_mode: host`, команда `--config /app/config.yaml --detailed_debug --keepalive_timeout 75`
- **redis**: `redis:7-alpine`, persistence включён (`--appendonly yes`), порт только на localhost
- Volumes: `config.yaml` монтируется как `:ro`, логи пишутся в `litellm_logs` volume

### config.yaml

Содержит: `model_list: []` + роутинг/настройки (`router_settings`, `litellm_settings`, `general_settings`).
Модели и ключи провайдеров — в БД (см. ниже). Монтируется read-only.

### .env

Основные переменные (права `600`, только root):
- `LITELLM_MASTER_KEY` — мастер-ключ для healthcheck и админ-доступа
- `DATABASE_URL` — подключение к Postgres
- `REDIS_HOST` / `REDIS_PORT`, `STORE_MODEL_IN_DB=True`, `LITELLM_JWT_SECRET`, `UI_USERNAME` / `UI_PASSWORD`
- **Ключей LLM-провайдеров в `.env` нет** — они хранятся в БД LiteLLM (credentials), см. ниже.

### Ключи провайдеров — только в БД (архитектура с 23.11.2026)

Провайдерские ключи **не хранятся** в `.env` и `config.yaml`. Источник истины — LiteLLM credentials в БД
(`LiteLLM_CredentialsTable`, значения зашифрованы); модели ссылаются на них через `litellm_credential_name`.
Так уже устроены DeepSeek (`deepseek_metapromt_1`) и Perplexity (`metapromt_perplexity`).

- `config.yaml`: `model_list: []` — модели только из БД (`STORE_MODEL_IN_DB=True`).
- `.env` (`chmod 600`, root): только bootstrap — `LITELLM_MASTER_KEY`, `DATABASE_URL`, `REDIS_*`,
  `STORE_MODEL_IN_DB`, `LITELLM_JWT_SECRET`, `UI_*`. Ключей провайдеров там нет.
- В `codoai_*` и любых других приложениях провайдерских ключей быть не должно: приложение ходит в LiteLLM
  по виртуальному ключу (с бюджетом), а не напрямую в OpenAI.

**Добавление/ротация провайдерского ключа (пример OpenAI):**

```bash
# 1. Создать credential в БД (значение шифруется LiteLLM):
ssh -A -o RemoteCommand=none ruvds-de "cd /srv/litellm && MASTER=\$(grep -m1 '^LITELLM_MASTER_KEY=' .env | cut -d= -f2-) && \
  curl -s -X POST http://127.0.0.1:4000/credentials \
    -H \"Authorization: Bearer \$MASTER\" -H 'Content-Type: application/json' \
    -d '{\"credential_name\":\"metapromt_openai\",\"credential_info\":{\"custom_llm_provider\":\"OpenAI\"},\"credential_values\":{\"api_key\":\"<НОВЫЙ_КЛЮЧ>\"}}'"
# 2. Добавить нужные модели через UI/API с litellm_credential_name=metapromt_openai.
#    Пересоздание контейнера НЕ нужно — модели и credentials читаются из БД.
```

Проверка: `GET /model/info` и `POST /v1/chat/completions` по нужной модели; `GET /health` → `unhealthy_count: 0`.

> **Открытый риск по шифрованию:** `LITELLM_SALT_KEY` не задан, поэтому credentials в БД шифруются
> дефолтным способом. Задать собственный SALT можно только вместе с повторным вводом ВСЕХ credentials
> (DeepSeek/Perplexity/OpenAI) — иначе существующие перестанут расшифровываться. Детали и план —
> `docs/openai_key_incident_2026-11-23.md`.

> **Исторически (до 23.11.2026) ключ OpenAI был в ДВУХ местах** — `OPENAI_API_KEY` в `.env` (модели из
> `config.yaml`) и credential `metapromt_openai` в БД. Именно это дублирование увеличивало поверхность
> утечки; 23.11.2026 OpenAI полностью удалён из конфига/env, оставлен только механизм БД.

### OpenAI-модели платформы (актуальный набор, 23.11.2026)

Источник истины — код `D:\DEV\platform`. Заведены в LiteLLM с credential `metapromt_openai`:

| Модель | Где используется |
|---|---|
| `gpt-5.5`, `gpt-5.4-mini`, `gpt-5.2` | agent LLM catalog (`be/src/core/agent_llm_models.py`, `ui/src/ui/constants/agentLlmModels.ts`), call summary, document generate, web enrich |
| `gpt-5.4-nano` | default агента v1 (`agent_v1_graph.py`), `scripts/setup_proclean_agent.py` |
| `whisper-1` | транскрибация (`services/transcription/providers/openai_whisper_provider.py`) |
| `text-embedding-3-large`, `text-embedding-3-small` | эмбеддинги (`services/search/openai_sellable_item_embeddings_v1.py`) |

Остальные legacy-имена (`gpt-4.1*`, `gpt-5-mini/nano`, `gpt-4o-mini` в `scripts/llm_probe.py`) в текущем
коде платформы не используются — не заводить. `deepseek-v4-pro` удалён из LiteLLM (deprecated), но
пока остаётся в коде платформы — см. TODO в `docs/openai_key_incident_2026-11-23.md`.

### Чистка нерабочих моделей (19.11.2026)

`/health` (с master key) — единственный надёжный способ увидеть все эндпоинты сразу: `healthy_endpoints` /
`unhealthy_endpoints`. Удалено как заведомо нерабочее:

- **`gpt-4.1-nano`** из `config.yaml` — модель отозвана на стороне OpenAI (`404 model deprecated`), проверка всегда красная;
- **wildcard `"*"` → `openai/{model}`** из `config.yaml` — healthcheck подставляет литеральный `{model}` и всегда получает `invalid model ID`;
  сам fallback остаётся полезным, но он не может быть «здоровым»; при возврате правила проверять `/health?model=<имя>` точечно, а не общий `/health`;
- **`perplexity/preset/deep-research` и `perplexity/preset/advanced-deep-research`** — неверные имена моделей у Perplexity (через UI/БД, удалены `POST /model/delete {"id": "<model_id>"}`);
- **дубль `perplexity/sonar`** (две записи в `LiteLLM_ProxyModelTable`, одна от 09.04.2026) — удалена старая.

Модели из БД удалять только через `POST /model/delete` с master key (он же чистит кэш роутера), не напрямую SQL.
После чистки: `healthy_count: 18, unhealthy_count: 0`; `perplexity/sonar` на `max_tokens: 5` отвечает `400` —
это ограничение Perplexity на минимальную длину ответа, а не ошибка шлюза.

## Диагностика

```bash
# Все контейнеры и их статус
ssh -A -o RemoteCommand=none ruvds-de "docker ps -a --format 'table {{.Names}}\t{{.Image}}\t{{.Status}}'"

# Использование диска/памяти
ssh -A -o RemoteCommand=none ruvds-de "df -h /; free -h; uptime"

# Логи systemd (если есть)
ssh -A -o RemoteCommand=none ruvds-de "journalctl -p err -n 20 --no-pager"

# Процессы LiteLLM
ssh -A -o RemoteCommand=none ruvds-de "ps aux | grep litellm | grep -v grep"

# Postgres-подключения к litellm_db
ssh -A -o RemoteCommand=none ruvds-de "ss -tnp | grep 5432"
```

## OpenCode

OpenCode v1.17.8 установлен на ruvds-de.

| Параметр | Значение |
|---|---|
| **Бинарник** | `/usr/local/bin/opencode` (symlink на `/root/.opencode/bin/opencode`) |
| **Версия** | 1.17.8 |
| **PATH** | Прописан в `/root/.bashrc`, symlink в `/usr/local/bin` для прямого доступа |

### OpenCode: вызов с локальной машины

```powershell
# Проверить версию
ssh -A -o RemoteCommand=none ruvds-de "opencode --version"

# Выполнить задачу (неинтерактивно, через opencode run)
ssh -A -o RemoteCommand=none ruvds-de "opencode run 'описание задачи'"

# Работа в конкретной директории (/srv)
ssh -A -o RemoteCommand=none ruvds-de "cd /srv && opencode run 'описание задачи'"

# Проверить статус Docker-контейнеров через opencode
ssh -A -o RemoteCommand=none ruvds-de "cd /srv && opencode run 'check docker containers status'"

# Управление моделями/провайдерами
ssh -A -o RemoteCommand=none ruvds-de "opencode models"
ssh -A -o RemoteCommand=none ruvds-de "opencode providers"

# Экспорт сессии (для отладки)
ssh -A -o RemoteCommand=none ruvds-de "opencode export"
```

### OpenCode: запуск web-интерфейса + SSH-туннель

```powershell
# 1. Запустить web-сервер на ruvds-de (в фоне, на localhost)
ssh -A -o RemoteCommand=none ruvds-de "nohup opencode web --host 127.0.0.1 --port 3000 > /tmp/opencode-web.log 2>&1 &"

# 2. Пробросить порт 3000 на локальную машину
ssh -N -L ruvdsde:3000:127.0.0.1:3000 ruvds-de

# 3. Открыть http://ruvdsde:3000 в браузере
```

### OpenCode: особенности удалённого запуска

- `opencode run "prompt"` — неинтерактивный режим, выполняет задачу и выходит. Это основной способ удалённого вызова.
- `opencode web` — запускает headless-сервер с web-интерфейсом. Требует SSH-туннель для доступа с локальной машины.
- `opencode [project]` (TUI) не работает через неинтерактивный SSH, нужен TTY (интерактивная сессия).
- Для работы с файлами на сервере (/srv/litellm/...) нужно вызывать opencode в нужной рабочей директории (`cd /srv/litellm && opencode run '...'`).
- Конфигурация opencode (провайдеры, ключи, agents) в `/root/.opencode/`.
- При первом запуске opencode запросит настройку провайдера моделей. Настрой через `opencode providers` или интерактивно при первом `opencode run`.

### OpenCode: обновление

```powershell
ssh -A -o RemoteCommand=none ruvds-de "opencode upgrade"
```

## YouTube Transcript (baoyu-youtube-transcript)

На ruvds-de установлен навык `baoyu-youtube-transcript` для скачивания субтитров с YouTube.
Локальный навык-обёртка: `youtube-transcript` (на Win11).

| Параметр | Значение |
|---|---|
| **Путь навыка** | `~/.config/opencode/skills/baoyu-youtube-transcript/` |
| **Скрипт** | `scripts/main.ts` (запуск через `npx -y bun`) |
| **Кэш** | `/tmp/youtube-transcript/` (JSON метаданные + raw transcript + images) |
| **Fallback** | `yt-dlp` (установлен через pip) |

### Быстрый запуск

```powershell
# Список доступных языков
ssh -A -o RemoteCommand=none ruvds-de "cd /tmp && npx -y bun ~/.config/opencode/skills/baoyu-youtube-transcript/scripts/main.ts '<url>' --list"

# Скачать английский транскрипт
ssh -A -o RemoteCommand=none ruvds-de "cd /tmp && npx -y bun ~/.config/opencode/skills/baoyu-youtube-transcript/scripts/main.ts '<url>' --chapters -o /tmp/transcript.md"

# Скопировать на локальную машину
ssh -A -o RemoteCommand=none ruvds-de "cat /tmp/transcript.md" > $env:USERPROFILE\Downloads\youtube-transcript.md

# Очистить временный файл на сервере (кэш /tmp/youtube-transcript/ остаётся)
ssh -A -o RemoteCommand=none ruvds-de "rm -f /tmp/transcript.md"
```

### Русский перевод

**Никогда не запрашивать русские субтитры с YouTube (`--translate ru`).**
- ruvds-de на облачном IP (Azure) — YouTube агрессивно блокирует такие IP
- Русские субтитры требуют второго API-запроса (en → ru), удваивая риск блокировки
- Вместо этого: скачать английский транскрипт на ruvds-de, затем перевести локально через DeepSeek v4 Pro (на Win11)

### Политика при блокировках YouTube

- **HTTP 429 = немедленная остановка.** Не повторять запросы. Облачный IP блокируется на часы.
- **Одна попытка.** Скрипт сам делает retry через `yt-dlp` один раз. Если оба пути провалились — стоп.
- **Не чередовать методы** (InnerTube → yt-dlp CLI → python api → ...). Каждый запрос идёт в зачёт лимита.
- **Использовать кэш.** Повторные запросы того же видео берут данные из `/tmp/youtube-transcript/`.
- При блокировке сообщить пользователю: «YouTube заблокировал IP ruvds-de. Подождите несколько часов.»

## Примечания

- **Healthcheck**: статус контейнера может показывать `unhealthy` — это нормально для образа `rollback-local`, в котором нет `curl`. LiteLLM при этом работает штатно.
- **После изменения `.env`**: обязательно `--force-recreate`, обычный `restart` не перечитывает `.env`.
- **Порт 4000 закрыт в UFW** (18.06.2026). Внешний доступ к LiteLLM только через `https://llm.codoproject.ru` (Nginx + TLS) или через SSH-туннель (`ruvdsde:4000` / `ruvdsde:8443`).
- **Swagger/docs закрыты** — `/docs`, `/redoc`, `/openapi.json` возвращают 403.
- **Admin UI** (`/ui`) защищён basic auth + IP-ограничением (`.htpasswd_litellm`).
- **Сервер используется как LLM-прокси** для Platform (переменная `LITELLM_BASE_URL` в `be/.env` указывает на `https://llm.codoproject.ru/v1`).
- **codoproject.ru** закрыт basic auth (18.06.2026). Исключение: `/n8n/` открыт без пароля.

## Agent Lessons Learned

### Диск переполнен: лог LiteLLM 81G → падение PostgreSQL (16.08.2026)

**Симптом:** LiteLLM Admin UI при логине пишет «Can't reach database server at `195.133.94.48`:`5432`». Кластер `postgresql@14-main` в статусе `down`/`failed`, порт 5432 не слушается. LiteLLM API при этом может отвечать (401 на `/health`).

**Причина:** json-лог Docker-контейнера LiteLLM (`--detailed_debug` + json-file логгер без ротации) вырос до **81G** → `/dev/sda1` заполнен на 100% → PostgreSQL checkpointer `PANIC: could not write to file ... No space left on device` → сервер остановился и не стартует (systemd-unit `failed`).

**Диагностика (по шагам, быстро):**
```bash
# 1. Диск 100%?
ssh -A -o RemoteCommand=none ruvds-de "df -h /"
# 2. PostgreSQL слушает?
ssh -A -o RemoteCommand=none ruvds-de "pg_lsclusters; ss -tnlp | grep 5432"
# 3. Логи PostgreSQL — искать "No space left on device"
ssh -A -o RemoteCommand=none ruvds-de "tail -n 40 /var/log/postgresql/postgresql-14-main.log"
# 4. Найти раздувшийся json-лог (главный виновник):
ssh -A -o RemoteCommand=none ruvds-de "ls -laSh /var/lib/docker/containers/*/*-json.log"
```

**Исправление:**
```bash
# 1. Освободить место сразу:
ssh -A -o RemoteCommand=none ruvds-de "journalctl --vacuum-size=200M"
ssh -A -o RemoteCommand=none ruvds-de "truncate -s 0 /var/lib/docker/containers/<id>/<id>-json.log"
# 2. Поднять PostgreSQL:
ssh -A -o RemoteCommand=none ruvds-de "systemctl start postgresql@14-main"
# 3. Ротация логов в /srv/litellm/docker-compose.yml (для litellm-сервиса):
#      logging:
#        driver: json-file
#        options: { max-size: "10m", max-file: "3" }
#    затем: cd /srv/litellm && docker compose up -d --force-recreate litellm
```

**Замечания:**
- `du -x /` и `find / -size +1G` могут зависать на переполненном диске — быстрее смотреть `ls -laSh /var/lib/docker/containers/*/*-json.log`.
- Перед `--force-recreate` litellm проверить `LITELLM_JWT_SECRET` в `.env` (правило ниже).
- `docker system df` НЕ показывает json-логи — они лежат в `/var/lib/docker/containers/`, а не в volumes/images.
- БД доступна по публичному IP (`195.133.94.48:5432`, hairpin NAT); для psql на сервере нужен `~/.pgpass` (см. урок про базу ниже).

### UFW оказался выключен — конфликт с файрволом ISPmanager (17.08.2026)

**Симптом:** периодические брутфорс-попытки на LiteLLM (`GET /v1/models`, `/models`,
`/credentials`, `/user/list`) со статусом 401 от сканер-ботов. В nginx
`litellm_access.log` их почти нет — атаки идут **напрямую на порт 4000**, минуя nginx
и fail2ban (jail'ы `nginx-liteLLM-*` мониторят только порт 443).

**Причина:** `ufw status` → `inactive`. Порт 4000 (`0.0.0.0:4000`, LiteLLM network_mode
host) и 5432 (`0.0.0.0:5432`) были открыты всему интернету. При этом `ufw.service` —
`enabled` и `active (exited)` (отработал при ребуте 07.08 с kernel-апгрейдом
6.8.0-1031→1064). Т.е. unit «жив», но его правила **затёрла панель ISPmanager**
(`/usr/local/mgr5`).

**Точный механизм:** ISPmanager (`ispmgr.conf` → `Firewall iptables`) хранит свои правила
в `/etc/ispiptable.conf` и применяет их на поднятие сети скриптом
`/etc/network/if-up.d/ispmgrfw`:
```sh
#!/bin/sh
ipset -R -! < /etc/ispipset.conf
iptables-restore < /etc/ispiptable.conf
ip6tables-restore < /etc/ispip6table.conf
```
`/etc/ispiptable.conf` задаёт `:INPUT ACCEPT [0:0]` и содержит только `ispmgr_*` цепочки.
`iptables-restore` этого файла **флашит весь ruleset и ставит INPUT=ACCEPT**, стирая UFW.
Это происходит при каждом ребуте — отсюда периодическое «самоотключение» UFW.

**Исправление (постоянное):** отключить boot-hook ISPmanager — тогда при ребуте UFW
загрузит свои правила и никто их не затёр.
```bash
ssh -A -o RemoteCommand=none ruvds-de "cp -a /etc/network/if-up.d/ispmgrfw /root/ispmgrfw.bak && chmod -x /etc/network/if-up.d/ispmgrfw"
```

**Исправление (разовое, если UFW уже выключен):**
```bash
ssh -A -o RemoteCommand=none ruvds-de "ufw --force enable"
```

**Проверка извне (с локальной Windows-машины):**
```powershell
curl.exe -s -o NUL -w "%{http_code}" --connect-timeout 6 http://195.133.94.48:4000/health   # 000 = закрыт
curl.exe -s -o NUL -w "%{http_code}" --connect-timeout 6 https://llm.codoproject.ru/health   # 401 = работает
curl.exe -s -o NUL -w "%{http_code}" --connect-timeout 6 http://195.133.94.48:5432/          # 000 = закрыт
```

**Замечания:**
- Сохранённые правила UFW (`/etc/ufw/user.rules`) уже корректны: `22/80/443/5678` Anywhere,
  `5432` только для `45.132.17.216` + docker-подсетей. `ufw enable` просто их восстанавливает.
- `curl` с самого сервера на `195.133.94.48:4000` проходит через hairpin NAT и НЕ показатель —
  проверять извне (с Windows-машины или другой VPS).
- `Firewall iptables` в `ispmgr.conf` оставлен как есть — он инертен, пока hook отключён.
  Реально грозит только если hook снова сделать исполняемым (например, после обновления
  панели) или начать менять правила через модуль «Firewall» в панели ISPmanager.
- Health-check (`scripts/health_check.py`) отслеживает исполняемость hook и предупредит,
  если его вернут.
- Диагностика причин: `last -x reboot shutdown`, `systemctl status ufw`,
  `grep -i firewall /usr/local/mgr5/etc/ispmgr.conf`, `iptables -S INPUT`,
  `ls -la /etc/network/if-up.d/ispmgrfw`, `cat /etc/ispiptable.conf`.

### Экранирование в PowerShell

При отправке команд через SSH из PowerShell **категорически избегать**:
- Вложенных кавычек разных типов (`"''"''""`)
- Экранирования `$` значками backtick или backslash внутри SSH-команды
- Python one-liner'ов внутри SSH — PowerShell ломает синтаксис `[...]`, `f'...'`, `for...in`
- Многострочных heredoc'ов в bash-команде (интерпретируются как PowerShell, не как bash)

**Рабочие подходы (в порядке предпочтения):**

1. **Писать Python-скрипт на сервер через heredoc и запускать отдельно:**
   ```powershell
   ssh -A -o RemoteCommand=none ruvds-de "cat > /tmp/script.py << 'PYEOF'
   ... код ...
   PYEOF
   python3 /tmp/script.py"
   ```
   Важно: внутри heredoc `<< 'PYEOF'` (с кавычками) не раскрываются dollar-переменные bash.

2. **Использовать base64 для обхода экранирования:**
   ```powershell
   $script = @'
   ... код с любыми символами ...
   '@
   $b64 = [Convert]::ToBase64String([System.Text.Encoding]::UTF8.GetBytes($script))
   ssh -A -o RemoteCommand=none ruvds-de "echo '$b64' | base64 -d | python3"
   ```

3. **Простые команды** — только двойные кавычки в SSH, однострочные grep/curl. Избегать `$` внутри команды.

### Доступ к БД LiteLLM

Пароль в `.env` содержит знаки `$$` (для Docker Compose экранирование переменных).
Реальный пароль БД: `{{LITELLM_PG_PASSWORD}}` (одинарные `$`).

Строка подключения (полная): `postgresql://plegkody:{{LITELLM_PG_PASSWORD}}@195.133.94.48:5432/litellm_db`

Через `psql` подключаться так:
```bash
ssh -A -o RemoteCommand=none ruvds-de "PGPASSWORD='{{LITELLM_PG_PASSWORD}}' psql -h 195.133.94.48 -p 5432 -U plegkody -d litellm_db -c '...'"
```

**Предпочтительнее**: запрашивать данные через LiteLLM REST API (см. ниже), а не напрямую в БД.

### Работа с LiteLLM API (порт 4000)

Мастер-ключ (из `.env`):
```
{{LITELLM_MASTER_KEY}}
```

Полезные endpoints (все требуют заголовок `Authorization: Bearer <master_key>`):

| Endpoint | Описание |
|---|---|
| `GET /key/list` | Список всех virtual keys (хешей) |
| `GET /key/info?key=<hash>` | Детальная инфа по ключу (key_name, spend, models, max_budget, created_at) |
| `GET /spend/logs?page_size=N` | Последние N spend-логов |
| `GET /health` | Healthcheck (только проверка доступности) |
| `GET /global/spend/logs?api_key=<hash>` | Логи по конкретному ключу |

**Важно**: `/spend/logs` может таймаутить при большом объёме логов. Используйте `page_size` и фильтры.

### Создание команды (team) и virtual key

Для создания новой команды (`metapromt_*`) и ключа по аналогии с существующими — НЕ вставлять строки в БД вручную (там хранится только SHA-256 хеш, реальный `sk-` ключ вернёт только API). Использовать два POST-эндпоинта с мастер-ключом:

| Endpoint | Body | Описание |
|---|---|---|
| `POST /team/new` | `{"team_alias": "...", "models": ["*"]}` | Создаёт команду; возвращает `team_id` |
| `POST /key/generate` | `{"key_alias": "...", "team_id": "<uuid>", "models": ["*"]}` | Создаёт ключ; **в ответе поле `key` = реальный `sk-...` ключ** (в БД его не будет) |

Структура по аналогии с `metapromt_*`: команда и ключ имеют одинаковый `key_alias` = имя, `models = ["*"]` (все модели), без бюджета. Поле `allowed_routes` пустое (`[]`) — это нормально, ограничений по маршрутам нет.

Мастер-ключ для этих вызовов читать из `/srv/litellm/.env` (`LITELLM_MASTER_KEY=...`), не хардкодить. Проверка работоспособности ключа: `GET /v1/models` с `Authorization: Bearer <новый_ключ>` → ожидается `200`.

**Проверка аналогии перед созданием (актуализировано 28.10.2026):** `GET /key/list` возвращает **список хешей строками** (`["b3fa4d…", …]`), а `GET /key/info?key=<hash>` на этом LiteLLM отвечает **404** — структуру ключей этим способом не посмотреть. Для сверки с существующими (`key_alias`, `team_id`, `models`) берите `/team/list` (там `team_alias`, `team_id`, `models`, `max_budget`) либо идите напрямую в БД (`LiteLLM_TeamTable`, `LiteLLM_VerificationToken`). Не полагайтесь на `/key/info`.

**Выдача ключа без попадания в контекст агента:** выполнять `/team/new` + `/key/generate` одним серверным python-скриптом, который сразу пишет `sk-` в файл (`chmod 600`), а в stdout печатает только `team_id`, маску ключа (`sk-xxxx…last4`, длину) и результат проверки `/v1/models`. Затем `scp` файла локально (не `cat`!) и удалить серверную копию (`shred -u`).

### Хеши ключей

LiteLLM хранит ключи в БД как SHA-256 хеш. API `/key/list` возвращает хеши, `/key/info` детали (включая `key_name` в формате `sk-...xxx`).

Отличить валидный ключ от невалидного: все 12 валидных ключей есть в выводе `/key/list`. Всё остальное — внешние попытки подбора.

### Контейнер может перезапускаться

LiteLLM контейнер (`rollback-local`) иногда самопроизвольно перезапускается. В логах это видно как `Up N seconds (health: starting)`.
После перезапуска API несколько секунд недоступен (Connection refused). Перед запросами к API всегда проверять:
```bash
ssh -A -o RemoteCommand=none ruvds-de "curl -fsS --connect-timeout 5 http://127.0.0.1:4000/health"
# Ожидается: exit code 22 (401 = работает, требует авторизацию)
# Если Connection refused — подождать 10s и повторить
```

### Диагностика внешних атак на LiteLLM

Для проверки кто шлёт запросы:
```bash
# Источники запросов (IP, endpoint, статус)
ssh -A -o RemoteCommand=none ruvds-de "docker logs litellm-litellm-1 --tail 500 2>&1 | grep -E '(POST|GET) .*HTTP' | sort | uniq -c | sort -rn | head -20"

# Уникальные хеши ключей из failed-запросов
ssh -A -o RemoteCommand=none ruvds-de "docker logs litellm-litellm-1 --tail 500 2>&1 | grep -oP \"user_api_key_hash.*?[a-f0-9]{64}\" | sort -u"

# Текущие подключения к порту 4000  
ssh -A -o RemoteCommand=none ruvds-de "ss -tnp | grep ':4000 '"

# Статус файрвола для порта 4000
ssh -A -o RemoteCommand=none ruvds-de "ufw status numbered | grep 4000"
```

### Файрвол и безопасность

**Файрвол: UFW (активен).** Порт 4000 (LiteLLM) и 5432 (Postgres) снаружи **закрыты**.
Наружу открыты только `22`, `80`, `443`, `5678`. Postgres `5432` разрешён только для
`45.132.17.216` (ruvds-ru-my) и Docker-подсетей `172.17.0.0/16`, `172.18.0.0/16`.
Доступ к LiteLLM — только через Nginx (`llm.codoproject.ru:443`) или SSH-туннель.

```bash
# Проверить статус и правила UFW
ssh -A -o RemoteCommand=none ruvds-de "ufw status verbose"
```

**ВНИМАНИЕ — конфликт с ISPmanager (HARD RULE):** на сервере стоит панель ISPmanager
(`/usr/local/mgr5`), у которой модуль файрвола настроен на iptables (`Firewall iptables` в
`/usr/local/mgr5/etc/ispmgr.conf`). Его boot-hook `/etc/network/if-up.d/ispmgrfw` на
каждом ребуте делает `iptables-restore < /etc/ispiptable.conf` (где `:INPUT ACCEPT`) и
**затирает правила UFW**. Поэтому boot-hook **отключён** (`chmod -x`, 17.08.2026) — это
постоянный фикс. Держать его отключённым; health-check следит за его исполняемостью.

```bash
# Проверить, что hook ISPmanager отключён (должно быть без 'x' в правах):
ssh -A -o RemoteCommand=none ruvds-de "ls -la /etc/network/if-up.d/ispmgrfw"
# Если снова исполняемый — отключить:
ssh -A -o RemoteCommand=none ruvds-de "chmod -x /etc/network/if-up.d/ispmgrfw"
```

**Правило на будущее:** ОДИН файрвол. Живём на UFW; модуль «Firewall» в панели ISPmanager
не использовать (при добавлении правил через панель ISPmanager пересоздаст
`/etc/ispiptable.conf` и может снова применить iptables в обход UFW).

### Fail2ban: whitelist (ignoreip) для LiteLLM — ОБЯЗАТЕЛЬНО при переезде сервера

Прокси LiteLLM защищён fail2ban-джейлами, которые **банят IP за HTTP 401**. Если наш
сервер пришлёт неверный ключ и получит 401 — забанят весь IP сервера, и весь трафик к
LiteLLM отвалится (агенты перестанут отвечать). Поэтому доверенные IP обязаны быть в
`ignoreip`.

Файл: `/etc/fail2ban/jail.d/litellm.conf`. Джейлы:

| Jail | maxretry | bantime |
|---|---|---|
| `nginx-liteLLM-401` | 5 | 86400 (24 ч) |
| `nginx-liteLLM-admin` | 3 | **604800 (7 дней)** |

Текущий `ignoreip` (держать в актуальном виде при переезде на новый сервер):

```
ignoreip = 91.219.151.244 94.198.52.193 45.132.17.216 172.17.0.0/16 172.18.0.0/16 172.19.0.0/16 127.0.0.0/8
```

- `91.219.151.244` + `94.198.52.193` — продуктивный сервер MetaPromt (SmartApe); **на нём же
  тест-контур**, оба выходят с одного IP → whitelist одного IP покрывает оба контура.
- `45.132.17.216` — сервер PLEGKODY `ruvds-ru-py`.

Добавить IP и применить:

```bash
cp /etc/fail2ban/jail.d/litellm.conf /etc/fail2ban/jail.d/litellm.conf.bak-$(date +%Y%m%d-%H%M%S)
sed -i 's|^ignoreip = .*|ignoreip = <IPs...>|' /etc/fail2ban/jail.d/litellm.conf
fail2ban-client reload
for j in nginx-liteLLM-admin nginx-liteLLM-401; do echo "[$j]"; fail2ban-client get $j ignoreip; done
```

Разбанить IP (после инцидента):

```bash
fail2ban-client status nginx-liteLLM-admin          # кто забанен
fail2ban-client set nginx-liteLLM-admin unbanip <IP>
```

**Урок (инцидент 11.10.2026):** новый сервер не был добавлен в `ignoreip` → невалидный ключ
(401) забанил IP хоста на 7 дней → прод и тест потеряли доступ к `llm.codoproject.ru:443`
(`connection refused`, при этом `:80` открыт). С рабочей станции `:443` отвечает — из-за
этого возникает ложное «прод работает, тест нет»: падает общий IP хоста. Полный разбор и
процедура: `docs/fail2ban_litellm_whitelist.md`.

### Отчёт по расходам (Spend Report)

**ВАЖНО:** для любых отчётов по расходам (по ключу, команде, за всё время) — **сразу идти в БД**, минуя LiteLLM REST API. Эндпоинт `/global/spend/logs` отдаёт данные только за последние ~30 дней и непригоден для исторических отчётов. Единственный источник полных данных — таблица `LiteLLM_SpendLogs` в PostgreSQL.

**Шаг 1 — Найти ключ по имени (API).** Только этот шаг делается через API:
- `GET /key/list` → получить хеши
- `GET /key/info?key=<hash>` → найти `key_alias` (имя), `team_id`, общий `spend`

**Шаг 2 — Создать `.pgpass` (один раз, если ещё нет):**
```bash
ssh -o RequestTTY=no -o RemoteCommand=none ruvds-de 'echo "127.0.0.1:5432:litellm_db:plegkody:{{LITELLM_PG_PASSWORD}}" > ~/.pgpass; chmod 600 ~/.pgpass'
```

**Шаг 3 — SQL-запрос в БД через base64 (PowerShell):**
```powershell
# По ключу:
$sql = @"
SELECT to_char("startTime", 'YYYY-MM') AS month,
       SUM(spend)::numeric(12,4) AS total_spend,
       COUNT(*) AS requests
FROM "LiteLLM_SpendLogs"
WHERE api_key = 'ХЕШ_КЛЮЧА'
GROUP BY month ORDER BY month;
"@

# По команде (team):
$sql = @"
SELECT to_char("startTime", 'YYYY-MM') AS month,
       SUM(spend)::numeric(12,4) AS total_spend,
       COUNT(*) AS requests
FROM "LiteLLM_SpendLogs"
WHERE team_id = 'UUID_КОМАНДЫ'
GROUP BY month ORDER BY month;
"@

$b64 = [Convert]::ToBase64String([System.Text.Encoding]::UTF8.GetBytes($sql))
ssh -o RequestTTY=no -o RemoteCommand=none ruvds-de "echo '$b64' | base64 -d > /tmp/sq.sql; PGPASSFILE=~/.pgpass psql -h 127.0.0.1 -p 5432 -U plegkody -d litellm_db -f /tmp/sq.sql"
```

**Шаг 0 — Найти team/ключ напрямую в БД (быстрее, чем API).** Для команд (`metapromt_muzzone`, `plegkody_family` и т.п.) проще сразу смотреть таблицу `LiteLLM_TeamTable` — в ней `team_alias` (имя) и `team_id` (UUID). Ключи — в `LiteLLM_VerificationToken` (колонка `key_alias`). Не нужно дёргать `/key/list` + `/key/info`, если искомое — команда.

```powershell
# Список всех команд с суммарным spend:
$sql = @"
SELECT team_id, team_alias, spend::numeric(12,4) AS spend
FROM "LiteLLM_TeamTable" ORDER BY team_alias;
"@
$b64 = [Convert]::ToBase64String([System.Text.Encoding]::UTF8.GetBytes($sql))
ssh -o RequestTTY=no -o RemoteCommand=none ruvds-de "echo '$b64' | base64 -d > /tmp/sq.sql; PGPASSFILE=~/.pgpass psql -h 127.0.0.1 -p 5432 -U plegkody -d litellm_db -f /tmp/sq.sql"
```

**Разбивка по неделям (weekly breakdown).** Неделя считается по ISO: `date_trunc('week', ...)` начинается с понедельника. Группировка по `week_start`; `week_end = week_start + 6`.

```powershell
# Разбивка по неделям для команды (team_id):
$sql = @"
SELECT date_trunc('week', "startTime")::date AS week_start,
       to_char(date_trunc('week', "startTime")::date + 6, 'YYYY-MM-DD') AS week_end,
       SUM(spend)::numeric(12,4) AS week_spend,
       COUNT(*) AS requests,
       SUM(total_tokens) AS tokens
FROM "LiteLLM_SpendLogs"
WHERE team_id = 'UUID_КОМАНДЫ'
GROUP BY week_start
ORDER BY week_start;
"@
$b64 = [Convert]::ToBase64String([System.Text.Encoding]::UTF8.GetBytes($sql))
ssh -o RequestTTY=no -o RemoteCommand=none ruvds-de "echo '$b64' | base64 -d > /tmp/sq.sql; PGPASSFILE=~/.pgpass psql -h 127.0.0.1 -p 5432 -U plegkody -d litellm_db -f /tmp/sq.sql"

# Разбивка по неделям + по модели (для анализа, что съело бюджет):
$sql = @"
SELECT date_trunc('week', "startTime")::date AS week_start,
       model, SUM(spend)::numeric(12,4) AS week_spend, COUNT(*) AS requests
FROM "LiteLLM_SpendLogs"
WHERE team_id = 'UUID_КОМАНДЫ'
GROUP BY week_start, model
ORDER BY week_start, week_spend DESC;
"@
$b64 = [Convert]::ToBase64String([System.Text.Encoding]::UTF8.GetBytes($sql))
ssh -o RequestTTY=no -o RemoteCommand=none ruvds-de "echo '$b64' | base64 -d > /tmp/sq.sql; PGPASSFILE=~/.pgpass psql -h 127.0.0.1 -p 5432 -U plegkody -d litellm_db -f /tmp/sq.sql"
```

**Разбивка по моделям (cost per model + средняя стоимость запроса).** Ключевой отчёт для сравнения «какие модели выгоднее». `avg_per_request = SUM(spend) / COUNT(*)`. Полезно вместе с разбивкой по неделям: `model` в таблице — это строка из колонки `model` (например `openai/gpt-5.4-mini`, `deepseek-v4-pro`, `text-embedding-3-large`).

```powershell
# Итог по моделям за период (средняя стоимость запроса на модель):
$sql = @"
SELECT model,
       SUM(spend)::numeric(12,4) AS total_spend,
       COUNT(*) AS requests,
       (SUM(spend)/NULLIF(COUNT(*),0))::numeric(12,6) AS avg_per_request
FROM "LiteLLM_SpendLogs"
WHERE team_id = 'UUID_КОМАНДЫ' AND "startTime" >= 'YYYY-MM-DD'
GROUP BY model
ORDER BY total_spend DESC;
"@
$b64 = [Convert]::ToBase64String([System.Text.Encoding]::UTF8.GetBytes($sql))
ssh -o RequestTTY=no -o RemoteCommand=none ruvds-de "echo '$b64' | base64 -d > /tmp/sq.sql; PGPASSFILE=~/.pgpass psql -h 127.0.0.1 -p 5432 -U plegkody -d litellm_db -f /tmp/sq.sql"

# Отдельная таблица на каждую модель: неделя × (стоимость, запросы, средняя стоимость запроса):
$sql = @"
SELECT model,
       date_trunc('week', "startTime")::date AS week_start,
       to_char(date_trunc('week', "startTime")::date + 6, 'DD.MM') AS week_end,
       SUM(spend)::numeric(12,4) AS week_spend,
       COUNT(*) AS requests,
       (SUM(spend)/NULLIF(COUNT(*),0))::numeric(12,6) AS avg_per_request
FROM "LiteLLM_SpendLogs"
WHERE team_id = 'UUID_КОМАНДЫ' AND "startTime" >= 'YYYY-MM-DD'
GROUP BY model, week_start
ORDER BY model, week_start;
"@
$b64 = [Convert]::ToBase64String([System.Text.Encoding]::UTF8.GetBytes($sql))
ssh -o RequestTTY=no -o RemoteCommand=none ruvds-de "echo '$b64' | base64 -d > /tmp/sq.sql; PGPASSFILE=~/.pgpass psql -h 127.0.0.1 -p 5432 -U plegkody -d litellm_db -f /tmp/sq.sql"
```

**Заметка про `avg_per_request`:** строка вида `openai/gpt-5.4-mini` и `gpt-5.4-mini` — разные записи `model`; у последней spend может быть `0.0000` при ненулевых запросах — это маршрут-алиас/неуспешные запросы, их стоит исключать из сравнения цены. `text-embedding-3-large` даёт очень низкую среднюю стоимость ($~0.0001) из-за дешёвых embedding-токенов.

**Полезные факты о схеме `LiteLLM_SpendLogs`:** `startTime` — `timestamp without time zone` (UTC), `spend` — `double precision` (USD), `total_tokens`/`prompt_tokens`/`completion_tokens` — `integer`, `model`, `team_id`, `status`. Для разбивки по неделям/месяцам агрегировать по `startTime` с `date_trunc`.

### Экранирование в PowerShell: уточнение про base64

**Heredoc `<< 'EOF'` (с кавычками) в bash-команде НЕ работает** при передаче через SSH из PowerShell. Несмотря на документацию bash, внутри `<< 'EOF'` dollar-знаки всё равно раскрываются bash'ем, потому что PowerShell проглатывает кавычки до передачи строки в SSH.

**Единственный надёжный способ** передать Python/SQL скрипт на сервер через SSH из PowerShell — base64:

```powershell
$script = @'
... любой код с $, {}, [], f-строками, любыми кавычками ...
'@
$b64 = [Convert]::ToBase64String([System.Text.Encoding]::UTF8.GetBytes($script))
ssh -o RequestTTY=no -o RemoteCommand=none ruvds-de "echo '$b64' | base64 -d | python3"
# или для SQL:
ssh -o RequestTTY=no -o RemoteCommand=none ruvds-de "echo '$b64' | base64 -d > /tmp/script.sql; PGPASSFILE=~/.pgpass psql ... -f /tmp/script.sql"
```

**SSH «Connection timed out during banner exchange»** — случается после запуска туннеля или множественных попыток подключения. Лечится ожиданием 30+ секунд. Ping проходит, TCP-рукопожатие проходит, но SSH-демон не отдаёт баннер — вероятно, срабатывает `MaxStartups` rate limiting.

**psql `-c` с пробелами** — `-c "SELECT 1 AS test"` внутри SSH-команды с внешними single-quotes разбивается на отдельные аргументы. Использовать только `-f <файл>` для SQL с пробелами.

### Embedding Connection Pool — Degradation After Uptime (КАНОНИЧЕСКОЕ)

#### Симптомы (как идентифицировать)

1. **Embedding-запросы падают с 500**, chat completions продолжают работать:
   ```
   litellm.InternalServerError: OpenAIException - Connection error.
   Received Model Group=text-embedding-3-large
   Available Model Group Fallbacks=None
   ```
2. **В LiteLLM Admin UI** (`/ui` → Logs) у failing-запроса:
   - `Duration: 0s` — мгновенный фейл, LiteLLM даже не дошёл до HTTP-запроса
   - `API Base: -` (пусто) — роутинг модели не резолвится
   - `Provider: -` (пусто)
   - `LiteLLM Retried: 2 times, LiteLLM Max Retries: 2` — все ретраи в тот же мёртвый пул
3. **У успешных запросов** (для сравнения) в UI видны: `API Base: https://api.openai.com/v1`, `Provider: openai`, `Duration: ~2s`
4. **Platform-специфичные признаки**: в `workflow_step_runs.output_data.errors` каскад ошибок:
   - `sellable_search_v2` → `LLMRequestError: 500 embedding`
   - `sellable_item_search` → `LLMRequestError: 500 embedding`
   - Затем `no results to fetch`, `current transaction is aborted` (каскад из-за shared DB connection)

#### Корневая причина

`httpx` connection pool в LiteLLM не пересоздаёт соединения при transient-сетевых сбоях (DNS/TCP/TLS к OpenAI). После первого же сбоя соединение в пуле помечается мёртвым, и все последующие запросы идут в то же мёртвое соединение. `num_retries: 2` не помогает — ретраи идут в тот же пул.

**Почему chat работает, а embedding нет:** OpenAI хостит `/v1/chat/completions` и `/v1/embeddings` на разных эндпоинтах/IP. httpx держит отдельные пулы для разных destination, поэтому сбой embedding-пула не затрагивает chat-пул.

**Усугубляющие факторы:**
- Версия: `ghcr.io/berriai/litellm:rollback-local` (litellm 1.81.1) — старый кастомный билд
- `rpm: 500` для wildcard-модели `*` — нет отдельных лимитов для embedding, что позволяет агенту (6-12 параллельных tool calls) быстро истощать работающие соединения
- `--keepalive_timeout 75` в docker-compose регулирует входящие соединения, а не исходящий httpx pool

#### Это НЕ исчерпание файловых дескрипторов (дифференциальная диагностика, 11.10.2026)

Проверялось по вопросу «а не кончились ли на ruvds-de дескрипторы, как на SmartApe?». **Версия «кончились fd» опровергнута.** Срез на живом сервере (при embedding 500 `Connection error`):

| Метрика | Значение | Вывод |
|---|---|---|
| `/proc/<litellm-pid>/fd` (открыто) | **~40** (30 socket + 6 pipe) | ничтожно мало |
| `Max open files` у процесса LiteLLM | **1048576 / 1048576** | лимит огромный (Docker default) |
| `/proc/sys/fs/file-nr` (allocated) | **3552** | вся ОС использует ~3.5k fd |
| `EMFILE` / `Too many open files` в логах | **0** | нет |
| `ESTABLISHED` к `:443` | **2** | единицы, не тысячи |
| `CLOSE_WAIT` / `TIME_WAIT` к `:443` | **0 / 0** | нет залипших/незакрытых подключений |

`ulimit -n` интерактивного root-шелла = `1024`, но это **шелл**, а не контейнер: контейнеру Docker задаёт `1048576` (`.HostConfig.Ulimits = null` → дефолт). «Кончиться» fd здесь не могут.

Сама ошибка — **не** `OSError: [Errno 24] Too many open files`, а `openai.APIConnectionError: Connection error` на `text-embedding-3-large`: **залипшее соединение в httpx-пуле** старого образа (см. «Корневая причина» выше), а не нехватка fd. Рестарт контейнера лечит; после рестарта (11.10.2026 08:06 UTC) логи пошли `POST /v1/embeddings 200 OK`.

Быстрая проверка (одной командой) перед тем как винить дескрипторы:
```bash
PID=$(docker inspect -f '{{.State.Pid}}' litellm-litellm-1); \
echo "fds=$(ls /proc/$PID/fd | wc -l)"; grep -i 'open files' /proc/$PID/limits; \
cat /proc/sys/fs/file-nr; \
docker logs litellm-litellm-1 --tail 20000 2>&1 | grep -c 'Too many open files'
```
Если `fds` сильно меньше лимита и счётчик `Too many open files` = 0 — причина в пуле httpx, а не в дескрипторах.

#### Диагностика

```powershell
# 1. Тест chat (должен работать при этой проблеме)
$body = @{model="gpt-4.1-mini"; messages=@(@{role="user"; content="hi"})} | ConvertTo-Json -Depth 3
Invoke-RestMethod -Uri "https://llm.codoproject.ru/v1/chat/completions" -Method Post -Body $body -ContentType "application/json" -Headers @{Authorization="Bearer sk-gd6yVGtuQvvkWxLq1c0T2A"} -TimeoutSec 15

# 2. Тест embedding (если 500 Connection error — подтверждена проблема)
$body = @{model="text-embedding-3-large"; input="test"} | ConvertTo-Json
Invoke-RestMethod -Uri "https://llm.codoproject.ru/v1/embeddings" -Method Post -Body $body -ContentType "application/json" -Headers @{Authorization="Bearer sk-gd6yVGtuQvvkWxLq1c0T2A"} -TimeoutSec 15

# 3. Альтернативно: тест через SSH-туннель (в обход Nginx)
$body = @{model="text-embedding-3-large"; input="test"} | ConvertTo-Json
Invoke-RestMethod -Uri "http://ruvdsde:4000/v1/embeddings" -Method Post -Body $body -ContentType "application/json" -Headers @{Authorization="Bearer sk-gd6yVGtuQvvkWxLq1c0T2A"} -TimeoutSec 15
```

#### Решение (оперативное)

Перезагрузка контейнера LiteLLM:

```bash
ssh -A -o RemoteCommand=none ruvds-de "cd /srv/litellm && docker compose restart litellm"
```

**Перед перезагрузкой** — проверить JWT secret (см. правило ниже). После перезагрузки подождать ~10 секунд, проверить healthcheck:
```bash
ssh -A -o RemoteCommand=none ruvds-de "sleep 10; curl -fsS -o /dev/null -w '%{http_code}' http://127.0.0.1:4000/health"
# Ожидается: 401 (API работает, требует авторизацию)
```

#### Решение (долгосрочное — на будущее)

1. **Обновить LiteLLM** с `rollback-local` на актуальный стабильный образ:
   ```bash
   # В /srv/litellm/docker-compose.yml заменить:
   #   image: ghcr.io/berriai/litellm:rollback-local
   # на:
   #   image: ghcr.io/berriai/litellm:main-stable
   ```
   Затем: `docker compose up -d --force-recreate litellm`. В свежих версиях httpx connection pool активнее чистит stale connections.

2. **Добавить `cooldown_time` в router_settings** (`config.yaml`) — LiteLLM будет временно исключать проблемный deployment из ротации:
   ```yaml
   router_settings:
     cooldown_time: 30  # секунд, исключать deployment после failure
   ```

3. **Cron healthcheck с авторестартом** — ежечасная проверка `/v1/embeddings` и перезагрузка при 500:
   ```bash
   # /etc/cron.hourly/litellm-embedding-healthcheck
   # или crontab: 0 * * * * /usr/local/bin/litellm-embedding-healthcheck.sh
   ```

### Перезагрузка LiteLLM и JWT Secret (HARD RULE)

**HARD RULE:** Перед любой перезагрузкой LiteLLM контейнера (`docker compose restart` / `down && up`) убедись, что в `.env` задан `LITELLM_JWT_SECRET`. Без него:
- После перезагрузки генерируется новый JWT secret
- Все существующие UI-сессии становятся невалидными
- LiteLLM Admin UI показывает "Key is blocked" / 401 на все запросы
- Пользователю нужно разлогиниться и зайти заново

**Как проверить наличие JWT secret:**
```bash
ssh -A -o RemoteCommand=none ruvds-de "grep LITELLM_JWT_SECRET /srv/litellm/.env"
```

**Если отсутствует — сгенерировать и добавить:**
```powershell
$secret = -join ((48..57) + (65..90) + (97..122) | Get-Random -Count 64 | ForEach-Object { [char]$_ })
ssh -A -o RemoteCommand=none ruvds-de "echo 'LITELLM_JWT_SECRET=$secret' >> /srv/litellm/.env"
```

**После добавления/изменения `.env` — использовать `--force-recreate`:**
```bash
ssh -A -o RemoteCommand=none ruvds-de "cd /srv/litellm && docker compose up -d --force-recreate litellm"
```
Обычный `restart` не перечитывает `.env`.

**Что делать если уже перезагрузили без JWT secret и UI сломался:**
1. Добавить `LITELLM_JWT_SECRET` в `.env` (как выше)
2. `docker compose up -d --force-recreate litellm`
3. Пользователю разлогиниться из LiteLLM UI и зайти заново
4. Данные (spend logs, ключи) — не затронуты, хранятся в PostgreSQL

### Nginx proxy_redirect для SSH-туннеля (HARD RULE)

**Проблема:** LiteLLM Admin UI после логина делает редирект (HTTP 3xx или JS) на URL без порта (`https://ruvdsde/ui/` вместо `https://ruvdsde:8443/ui/`). Браузер получает "This site can't be reached".

**Причина:** `proxy_redirect` был только в блоке `location /ui/`, а логин-эндпоинт (`/login`, `/token` и др.) попадают в `location /`. Редирект с этих эндпоинтов не переписывался.

**HARD RULE:** `proxy_redirect` директивы должны быть **и в основном `location /` блоке**, и в `location /ui/`. Проверить:

```bash
ssh -A -o RemoteCommand=none ruvds-de "grep -A5 'location / {' /etc/nginx/sites-available/litellm.conf | grep proxy_redirect"
```

Ожидаемый вывод (3 строки в каждом location):
```
proxy_redirect http://localhost/ https://ruvdsde:8443/;
proxy_redirect https://localhost/ https://ruvdsde:8443/;
proxy_redirect http://127.0.0.1:4000/ https://ruvdsde:8443/;
```

**Если отсутствуют в `location /` — добавить (Python скриптом через base64):**

```powershell
$script = @'
path = "/etc/nginx/sites-available/litellm.conf"
with open(path) as f:
    config = f.read()

old = "    location / {\n        # Proxy to LiteLLM service on localhost:4000\n        proxy_pass http://127.0.0.1:4000;"
new = "    location / {\n        # Fix redirect URLs for SSH tunnel (port 8443)\n        proxy_redirect http://localhost/ https://ruvdsde:8443/;\n        proxy_redirect https://localhost/ https://ruvdsde:8443/;\n        proxy_redirect http://127.0.0.1:4000/ https://ruvdsde:8443/;\n\n        # Proxy to LiteLLM service on localhost:4000\n        proxy_pass http://127.0.0.1:4000;"

if old in config:
    config = config.replace(old, new)
    with open(path, "w") as f:
        f.write(config)
    import subprocess
    r = subprocess.run(["nginx", "-t"], capture_output=True, text=True)
    print(r.stderr)
    if "syntax is ok" in r.stderr:
        subprocess.run(["nginx", "-s", "reload"])
        print("Nginx reloaded OK")
'@
$b64 = [Convert]::ToBase64String([System.Text.Encoding]::UTF8.GetBytes($script))
ssh -o RequestTTY=no -o RemoteCommand=none ruvds-de "echo '$b64' | base64 -d > /tmp/fix_nginx_redirect.py; python3 /tmp/fix_nginx_redirect.py"
```

### Ограничение proxy_redirect

`proxy_redirect` перехватывает только HTTP 3xx Location-заголовки. Если LiteLLM UI делает **JavaScript-редирект** (`window.location = ...`), Nginx не может его переписать. В этом случае единственное решение — попросить пользователя:
1. Открыть **инкогнито/приватное** окно браузера
2. Перейти на `https://ruvdsde:8443/ui/` вручную (не по редиректу)
3. После входа браузер запомнит корректный URL


### Post-Reboot Recovery — три уязвимости после нештатной перезагрузки (08.08.2026)

После внезапного ребута сервера (сбой питания/ядра/хостера) проявились три проблемы одновременно. Все три — следствие конфигурации, не рассчитанной на сценарий «сервер упал и перезагрузился». Ниже диагностика и профилактика для каждой.

#### 1. Redis AOF corruption — контейнер в цикле рестарта

**Симптомы:** `docker ps` показывает `litellm-redis-1` в статусе `Restarting (1)`. LiteLLM не может подключиться к Redis.

**Причина:** Redis с `appendonly yes` пишет все операции в AOF-файл. При жёстком выключении запись обрывается — хвост файла битый. При старте Redis видит битый AOF и падает, Docker перезапускает его → цикл.

**Диагностика:**
```bash
ssh -A -o RemoteCommand=none ruvds-de "docker logs litellm-redis-1 --tail 20 2>&1 | grep -i 'bad file format\|AOF'"
```

**Исправление:**
```bash
# Остановить Redis, чтобы не мешал
ssh -A -o RemoteCommand=none ruvds-de "docker stop litellm-redis-1"

# Починить AOF через docker run с тем же volume
ssh -A -o RemoteCommand=none ruvds-de "echo 'y' | docker run --rm -i -v litellm_redis_data:/data:rw redis:7-alpine redis-check-aof --fix /data/appendonlydir/appendonly.aof.*.incr.aof"

# Перезапустить стек
ssh -A -o RemoteCommand=none ruvds-de "cd /srv/litellm && docker compose restart redis litellm"
```

**Профилактика:**
- В docker-compose для Redis: `command: redis-server --appendonly yes --aof-use-rdb-preamble yes` — RDB-preamble устойчивее к обрыву, чем чистый AOF.
- Cron раз в сутки: `redis-check-aof --fix` с предварительным бэкапом AOF-файла.
- Мониторинг: алерт если `docker ps` показывает `Restarting` дольше 60 секунд.

#### 2. fail2ban заблокировал Docker-контейнер n8n

**Симптомы:** n8n не может подключиться к LiteLLM (`https://llm.codoproject.ru/v1`), ошибка «Connection refused». Хотя сервер работает, curl с хоста проходит.

**Причина:** fail2ban (jail `nginx-liteLLM-admin`) видит HTTP 401 в `/var/log/nginx/litellm_access.log` и банит IP источника. Проблема в том, что fail2ban **не различает**:
- UI-логин (`POST /login` с формы) — где 401 = подбор пароля
- API-запрос без ключа (`POST /v1/chat/completions`) — где 401 = нормальный ответ

Контейнер n8n на Docker bridge-сети (`172.18.0.2`) стучится в LiteLLM через nginx → его 401-ответы от API-запросов попадают в тот же лог, что и UI-логины → fail2ban банит контейнер. Три ошибки за 10 минут → бан на 7 дней (`bantime: 604800` в `nginx-liteLLM-admin`).

**Диагностика:**
```bash
# Проверить, не забанен ли контейнер
ssh -A -o RemoteCommand=none ruvds-de "iptables -L f2b-nginx-liteLLM-admin -n | grep 172.18"
# Проверить статус fail2ban
ssh -A -o RemoteCommand=none ruvds-de "fail2ban-client status nginx-liteLLM-admin"
```

**Исправление:**
```bash
# Убрать IP из iptables
ssh -A -o RemoteCommand=none ruvds-de "iptables -D f2b-nginx-liteLLM-admin -s 172.18.0.2 -j REJECT"
# Убрать из базы fail2ban
ssh -A -o RemoteCommand=none ruvds-de "fail2ban-client set nginx-liteLLM-admin unbanip 172.18.0.2"
# Перезагрузить fail2ban
ssh -A -o RemoteCommand=none ruvds-de "fail2ban-client reload"
```

Также нужно добавить `extra_hosts` в docker-compose n8n (`/srv/n8n/docker-compose.yml`) — чтобы трафик шёл через Docker bridge, а не через публичный IP (hairpin NAT):
```yaml
extra_hosts:
  - "llm.codoproject.ru:172.18.0.1"
```

**Профилактика (HARD RULE):**
- **Сразу при настройке fail2ban** добавить в `ignoreip` все внутренние сети: `127.0.0.0/8 10.0.0.0/8 172.16.0.0/12 192.168.0.0/16` и подсети Docker bridge.
- **Конфиг fail2ban** (`/etc/fail2ban/jail.d/litellm.conf`): в обоих джайлах (`nginx-liteLLM-401` и `nginx-liteLLM-admin`) поле `ignoreip` должно включать Docker-подсети:
  ```
  ignoreip = 45.132.17.216 172.17.0.0/16 172.18.0.0/16 172.19.0.0/16 127.0.0.0/8
  ```
- **Для межконтейнерного трафика** (n8n → LiteLLM) предпочтительнее использовать прямой порт `http://172.18.0.1:4000/v1` в обход nginx. Нет nginx = нет access-лога = нет риска бана.
- **Разделить access-логи в nginx**: для `/ui/` и `/login` — один лог (мониторится fail2ban), для API (`/v1/*`) — другой (не мониторится). Тогда API-ошибки не будут триггерить fail2ban.

#### 3. Orphan PostgreSQL transaction блокирует Prisma миграцию

**Симптомы:** После рестарта LiteLLM контейнер висит в `health: starting`, порт 4000 не поднимается. `docker top` показывает процесс `prisma migrate deploy` или `prisma migrate diff` на 67-97% CPU. LiteLLM логи обрываются на `Running prisma migrate deploy`.

**Причина:** При внезапном ребуте сервера PostgreSQL-соединение старого контейнера LiteLLM не было закрыто нормально. Осталась транзакция в состоянии `idle in transaction`, которая держит блокировку на `information_schema`. При старте нового контейнера `prisma migrate deploy` → `prisma migrate diff` делает запрос к `information_schema` для сравнения схем — запрос упирается в блокировку и висит бесконечно, сжигая CPU в цикле ретрая.

**Диагностика:**
```bash
# Найти зависшие транзакции
ssh -A -o RemoteCommand=none ruvds-de "PGPASSFILE=~/.pgpass psql -h 127.0.0.1 -p 5432 -U plegkody -d litellm_db -c \"SELECT pid, state, age(now(), query_start) AS duration, left(query, 100) FROM pg_stat_activity WHERE state = 'idle in transaction' ORDER BY query_start;\""
# Проверить, что prisma migrate висит
ssh -A -o RemoteCommand=none ruvds-de "docker top litellm-litellm-1 | grep prisma"
```

**Исправление:**
```bash
# Убить зависшую транзакцию (PID из запроса выше)
ssh -A -o RemoteCommand=none ruvds-de "PGPASSFILE=~/.pgpass psql -h 127.0.0.1 -p 5432 -U plegkody -d litellm_db -c 'SELECT pg_terminate_backend(<PID>);'"
# LiteLLM сам продолжит старт, миграция пройдёт
```

**Профилактика (HARD RULE):**
- **Настроить `idle_in_transaction_session_timeout` в PostgreSQL** (`postgresql.conf`):
  ```
  idle_in_transaction_session_timeout = 300000  # 5 минут
  ```
  После этого PostgreSQL сам убивает транзакции, висящие дольше указанного времени. Применить: `SELECT pg_reload_conf();` или рестарт PostgreSQL.
- **После любого внезапного ребута сервера** первым делом проверять `pg_stat_activity` на зависшие транзакции перед рестартом любых сервисов.
- **Рассмотреть запуск `prisma migrate deploy` только при изменении схемы**, а не при каждом старте контейнера. Как минимум — добавить таймаут на migrate в docker-compose (healthcheck с `start_period`).


---

## Telegram Proxy (tg-gateway) — шлюз для Telegram Bot API

Тонкий FastAPI-шлюз, дающий ботам с российского сервера общаться с Telegram
(исходящие к `api.telegram.org` из РФ блокируются). Полное описание — в репозитории
в `docs/dev/project_description.md`. Репозиторий: `git@github.com:plegkody/telegram-proxy` (private).

**Публичный адрес:** `https://proxy.codoproject.ru`

### Ключевые пути и параметры

| Параметр | Значение |
|---|---|
| Публичный URL | `https://proxy.codoproject.ru` (A → 195.133.94.48, DNS Yandex) |
| systemd unit | `telegram-gateway` (User=tg-gateway) |
| Каталог | `/opt/telegram-gateway` (git-репо, owner tg-gateway) |
| venv | `/opt/telegram-gateway/.venv` (Python 3.10.12) |
| Внутренний порт | `127.0.0.1:9010` (uvicorn `app.main:app`) |
| .env | `/opt/telegram-gateway/.env` (chmod 600) |
| Логи приложения | `/var/log/telegram-gateway/{app.log,error.log}` |
| Nginx vhost | `/etc/nginx/sites-available/proxy.codoproject.ru.conf` |
| TLS-сертификат | `/etc/letsencrypt/live/proxy.codoproject.ru/` (auto-renew) |
| Deploy key (RO) | `/etc/telegram-gateway/deploy_key` (+ `known_hosts`) |
| sudoers | `/etc/sudoers.d/telegram-gateway` (рестарт без пароля) |
| git remote | `git@github.com:plegkody/telegram-proxy.git` (через deploy key) |

### Статус / управление сервисом

```bash
ssh -A -o RemoteCommand=none ruvds-de "systemctl status telegram-gateway --no-pager | head -12"
ssh -A -o RemoteCommand=none ruvds-de "systemctl restart telegram-gateway"
ssh -A -o RemoteCommand=none ruvds-de "systemctl is-enabled telegram-gateway; systemctl is-active telegram-gateway"
```

### Проверки (health / redirect / сквозной прокси)

```bash
# health через публичный HTTPS
ssh -A -o RemoteCommand=none ruvds-de "curl -fsS https://proxy.codoproject.ru/health"
# редирект 80 -> 443
ssh -A -o RemoteCommand=none ruvds-de "curl -sS -o /dev/null -w '%{http_code} -> %{redirect_url}\n' http://proxy.codoproject.ru/health"
# сквозной проход до Telegram (fake token -> ждём 401 от Telegram)
ssh -A -o RemoteCommand=none ruvds-de "curl -sS https://proxy.codoproject.ru/bot123456:FAKE/getMe"
```

### Обновление кода (git pull → авто-рестарт)

Post-merge hook при `git pull` сам запускает `scripts/deploy_after_pull.sh`
(pip install → pytest → `sudo systemctl restart` → health). Аутентификация — по
read-only deploy key (SSH-агент не нужен).

```bash
ssh -A -o RemoteCommand=none ruvds-de "sudo -u tg-gateway git -C /opt/telegram-gateway pull --ff-only"
# принудительный деплой (если git уже актуален):
ssh -A -o RemoteCommand=none ruvds-de "cd /opt/telegram-gateway && sudo -u tg-gateway ./scripts/deploy_after_pull.sh 2>&1 | tail -20"
```

### Изменение конфигурации (.env)

```bash
ssh -A -o RemoteCommand=none ruvds-de "nano /opt/telegram-gateway/.env"   # либо через base64
ssh -A -o RemoteCommand=none ruvds-de "systemctl restart telegram-gateway"
```

Боевые данные: `ALLOWED_BOT_TOKENS` (allowlist, пусто = выключен),
`WEBHOOK_ROUTES_JSON` (боты, `target_url` РФ-бэкенда, секреты).

### Логи

```bash
ssh -A -o RemoteCommand=none ruvds-de "tail -n 100 /var/log/telegram-gateway/app.log"
ssh -A -o RemoteCommand=none ruvds-de "journalctl -u telegram-gateway -n 100 --no-pager"
ssh -A -o RemoteCommand=none ruvds-de "tail -n 50 /var/log/nginx/proxy.codoproject.ru.error.log"
```

### Nginx / TLS

vhost на 443 со стриминг-настройками (`client_max_body_size 0`,
`proxy_request_buffering off`, `proxy_buffering off`), `access_log off`
(в URL есть bot token). Сертификат Let's Encrypt, авто-renew (certbot timer).

```bash
ssh -A -o RemoteCommand=none ruvds-de "nginx -t && systemctl reload nginx"
ssh -A -o RemoteCommand=none ruvds-de "certbot certificates | grep -A3 proxy.codoproject.ru"
```

### Deploy key (GitHub)

Приватный репозиторий. Для автономного `git pull` от `tg-gateway` в репозиторий
добавлен **read-only deploy key** (публичная часть — `/etc/telegram-gateway/deploy_key.pub`).
git настроен через `core.sshCommand` (использует этот ключ + `/etc/telegram-gateway/known_hosts`).

### Agent Lessons Learned — Telegram Proxy

- **Python 3.10 на сервере**: код должен быть 3.10-совместимым (`timezone.utc`, не
  `datetime.UTC`). Стандартный `python3 -m venv` берёт 3.10.12.
- **systemd EnvironmentFile + JSON**: сложный `WEBHOOK_ROUTES_JSON` с кавычками/
  пробелами может парситься systemd криво. Если проявится — переключить сервис на
  чтение `.env` самим pydantic (убрать `EnvironmentFile`, оставить `WorkingDirectory`).
- **DNS Yandex anycast**: после правки записи ноды `dns1/dns2.yandex.net` какое-то
  время отдают ответ неконсистентно; сбрасывать локальный кеш `rndc flush`, проверять
  `dig +short proxy.codoproject.ru A @dns1.yandex.net`. Host в панели Yandex —
  относительный (`proxy`, не `proxy.codoproject.ru`, иначе двойной суффикс).
- **Не логировать `/bot...`**: `access_log off` в nginx и `--no-access-log` у uvicorn —
  в URL bot token.
- **Сосуществование**: name-based vhost, отдельный порт 9010, отдельный юзер — LiteLLM/
  n8n/codoproject.ru не затрагиваются.

### Добавление нового бота в Telegram Proxy

Когда оператор даёт **новый bot token** и просит «добавить в прокси» — агент
выполняет процедуру ниже. Секреты генерируются **на сервере** скриптом; агент их
**не читает** (только выводит на экран нессекретный статус и кладёт полный список
секретов в локальный файл, который открывает в Notepad++ для оператора).

**Что нужно от оператора:**
- `token` (обязательно) — из @BotFather;
- `bot_id` — служебное имя (напр. `mycompany_project_bot`); если не задан — уточнить;
- `target_url` — endpoint РФ-бэкенда. **Стандартный шаблон для ботов MetaPromt Platform:**
  `https://portal.metapromt.ru/api/v1/integrations/telegram/webhook/<bot_id>`.
  Все боты используют этот единый паттерн, `bot_id` — служебное имя бота.
  Домен — **`portal.metapromt.ru`** (актуальный прод). Устаревший `portal.metapromt.com`
  резолвится в старый сервер `84.252.143.236` и недоступен — в `target_url` его не использовать.
  Проверено 05.11.2026 с самого шлюза: `portal.metapromt.ru/health` → `200`,
  webhook-эндпоинт отвечает `403` без валидной HMAC-подписи (эндпоинт живой).
  Если РФ-бэкенд ещё не готов — можно временно `https://httpbin.org/post` (для проверки relay), заменить позже.

**Скрипт:** `scripts/tg_add_bot.py` (ассет этого навыка). Делает всё атомарно:
генерит `path_secret` / `telegram_secret` / `gateway_secret`, мёржит бота в
`.env` (`ALLOWED_BOT_TOKENS` + `WEBHOOK_ROUTES_JSON`, компактный JSON без пробелов —
безопасен для systemd), рестартит сервис, `setWebhook`, self-test, пишет файл секретов.

**Шаг 1 — залить скрипт на сервер (base64) и запустить:**

```powershell
$py = Get-Content "D:\DEV\metapromt_infra\servers\metapromt-ruvds-de\skills\metapromt-ruvds-de\scripts\tg_add_bot.py" -Raw
$b64 = [Convert]::ToBase64String([System.Text.Encoding]::UTF8.GetBytes($py))
ssh -A -o RemoteCommand=none ruvds-de "echo '$b64' | base64 -d > /root/tg_add_bot.py"

# запуск (подставить bot_id / token / target-url):
ssh -A -o RemoteCommand=none ruvds-de "python3 /root/tg_add_bot.py --bot-id <BOT_ID> --token <TOKEN> --target-url <TARGET_URL> --secrets-out /root/tg_secrets_<BOT_ID>.txt"
```

Ожидаемый (нессекретный) вывод: `env_updated`, `service_restart: health=ok`,
`setWebhook: ok=True`, `webhook_info: url=.../<path_secret> pending=0`,
`selftest: correct=200 wrong_path=404 wrong_tg_secret=403`, `secrets_written`.
(`correct=200` при живом `target_url`; `502` = секреты приняты, но target недоступен.)

**Шаг 2 — забрать секреты в локальный файл (агент их НЕ читает) и открыть в Notepad++:**

```powershell
# редирект в файл -> содержимое не попадает в вывод агента
ssh -A -o RemoteCommand=none ruvds-de "cat /root/tg_secrets_<BOT_ID>.txt" | Set-Content -LiteralPath "C:\Users\plegk\AppData\Local\Temp\opencode\tg_secrets_<BOT_ID>.txt" -Encoding UTF8
# удалить копию с сервера
ssh -A -o RemoteCommand=none ruvds-de "shred -u /root/tg_secrets_<BOT_ID>.txt; rm -f /root/tg_add_bot.py"
Start-Process "C:\Program Files\Notepad++\notepad++.exe" -ArgumentList "C:\Users\plegk\AppData\Local\Temp\opencode\tg_secrets_<BOT_ID>.txt"
```

**Шаг 3 — оператору:** из файла берётся `gateway_secret` и `bot_id` для РОССИЙСКОГО
backend (endpoint `/internal/telegram/<bot_id>`, проверка HMAC ключом `gateway_secret`).
`path_secret` / `telegram_secret` живут только на шлюзе, оператору для РФ не нужны.

**Проверка исходящего канала (getMe, токен не секрет):**

```powershell
ssh -A -o RemoteCommand=none ruvds-de "curl -sS https://proxy.codoproject.ru/bot<TOKEN>/getMe"
```

**Обновление `target_url` (секреты сохраняются):** повторный запуск с тем же
`--bot-id` и новым `--target-url` **сохраняет** существующие секреты и меняет только
target + переставляет webhook (важно: `gateway_secret`, уже отданный РФ-бэкенду, не
протухает). Форс-ротация секретов — флаг `--rotate-secrets`.

**Удаление бота:** `python3 /root/tg_add_bot.py --remove <BOT_ID>` — убирает маршрут
из `.env` (allowlist и Telegram-webhook не трогает, т.к. токен может быть общим).

## LiteLLM: команды и виртуальные ключи (создание)

Admin API слушает **только локально на сервере** — `http://127.0.0.1:4000`, авторизация
мастер-ключом из `/srv/litellm/.env` (`LITELLM_MASTER_KEY`). Публичный OpenAI-совместимый
endpoint — `https://llm.codoproject.ru/v1`.

Порядок (скрипт запускать на сервере через `python3`, мастер-ключ читать из файла — не из
командной строки):

1. `GET /team/list` → искать `team_alias`; если нет — `POST /team/new`
   `{"team_alias": "<name>", "models": ["*"], "metadata": {...}}`.
2. `GET /key/list?team_id=<team_id>&return_full_object=true` → искать `key_alias`;
   если нет — `POST /key/generate`
   `{"team_id": "<team_id>", "key_alias": "<name>", "models": ["*"]}`.
3. Значение ключа (`key`, `sk-...`) возвращается **только в ответе `/key/generate`** —
   сохранять сразу; позже в API доступен лишь хеш (`token`), восстановить значение нельзя.
4. Проверка: `GET /v1/models` с `Authorization: Bearer <key>` → `200`.

Правила: один ключ на команду (`key_alias` = имя команды, без `user_id`) — так расход и
лимиты разделяются в LiteLLM; значения ключей писать **сразу в файл** в git-ignored
`secrets/` и не выводить в чат/контекст (stdout скрипта — только маска `sk-XXX...XXXX`);
временные файлы с ключами на сервере удалять после скачивания.

**Урок:** консольный вывод русских строк из файлов репозитория через PowerShell выглядит
как `?????` — это проблема отображения, не файла; для правок использовать инструменты,
которые пишут UTF-8.
