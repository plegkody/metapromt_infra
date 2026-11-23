# Инцидент: утечка/злоупотребление OpenAI-ключом и переход на хранение ключей только в БД

**Дата:** 23.11.2026
**Сервер:** `metapromt-ruvds-de` (ruvds-de, 195.133.94.48)
**Статус:** OpenAI полностью выведен из LiteLLM; новый project-scoped ключ ещё не заведён (см. открытые задачи).

## 1. Итог (TL;DR)

- В LiteLLM ключ OpenAI хранился **в двух независимых местах**: `OPENAI_API_KEY` в `/srv/litellm/.env`
  (для моделей из `config.yaml`) и credential `metapromt_openai` в БД (для моделей из UI).
- Все эти файлы имели права **`644`** (читаемы любым локальным пользователем). На сервере есть
  shell-пользователи `dgutman` (с `sudo NOPASSWD: ALL`) и `plegkody`; ключ также был размазан
  по `.env.production` трёх `codoai`-приложений.
- Живыми оказались два ключа: новый `…y3wA` (LiteLLM) и `…DwIA` (codoai_corp). Оба отозваны оператором.
  Старые `…RP4A` и `…ga0A` уже были недействительны (401).
- 23.11.2026 OpenAI **полностью удалён** из LiteLLM (config, env, DB) и из `codoai`-файлов;
  ключи провайдеров теперь хранятся **только в БД** (credentials), как давно сделано для DeepSeek.

## 2. Где физически лежал ключ (на момент разбора)

| Ключ (хвост) | Файл | Владелец/права | Статус в OpenAI |
|---|---|---|---|
| `…y3wA` | `/srv/litellm/.env` | `root:root 644` | LIVE → отозван |
| `…y3wA` | credential `metapromt_openai` (БД) | — | LIVE → отозван |
| `…DwIA` | `/srv/codoai_corp/be/.env.production` | `root:root 644` | LIVE → отозван |
| `…RP4A` | `/srv/litellm/.env.bak-20261119-111357` | `644` | мёртв (401) |
| `…ga0A` | `codoai_3keys/.env.production`, `codoai_plegkody/.env.production`, `codoai_corp/.env.production`, `codoai_corp/be/migrations/.env.production`, `/root/codoai/be/.env` | `644` (кроме `/root/codoai` — 600) | мёртв (401) |

Дополнительно: в `codoai_*` `.env.example` лежит **заглушка** `sk-proj-........` — в git уходила она,
реального ключа в истории репозиториев нет (проверено `git log -S`).

## 3. Векторы утечки (почему ключ мог уплыть)

1. **`644` на секретах** — ключ читал любой локальный пользователь/процесс. `dgutman` имеет
   `NOPASSWD: ALL`, т.е. фактически root; `presentstan@codoproject.ru` — прямой root-SSH-ключ.
2. **Дублирование по 6–7 каталогам** разных приложений — одна утёкшая копия = весь ключ.
3. **Сырой ключ использовался приложениями напрямую** (`codoai_corp`), минуя LiteLLM и его учёт
   расходов, — такие траты не видны в `LiteLLM_SpendLogs`.
4. Внешний скан 443 (например, `34.178.110.84` — ~49k запросов, 47k из них 401) сам по себе ключ
   не вытащил (LiteLLM и `/ui` держат авторизацию), но показывает постоянное давление на периметр.

**Чего не нашли (важно):** нет признаков взлома сервера (веб-шеллов, свежих правок в webroot,
неизвестных сервисов/контейнеров). UFW активен, порты `4000` и `5432` снаружи закрыты, SSH —
только по ключам, fail2ban работает. Утечка — следствие слабой гигиены секретов, а не RCE.

## 4. Что сделано 23.11.2026

LiteLLM:

- `config.yaml`: `model_list` очищен (`model_list: []`) — все OpenAI-правила из конфига удалены
  (бэкап: `config.yaml.bak-20261123-105836`).
- `.env`: удалена строка `OPENAI_API_KEY`; права выставлены `600 root`; удалён мёртвый `.env.bak-*`.
- БД: удалены OpenAI-модели `gpt-4.1`, `gpt-5.4-mini`, `gpt-5.4-nano`, `text-embedding-3-small`,
  `text-embedding-3-large` (через `POST /model/delete`) и credential `metapromt_openai`.
- Контейнер пересоздан (`docker compose up -d --force-recreate litellm`).
- Проверка: `/model/info` = только `deepseek-v4-flash`, `deepseek-v4-pro`,
  `openrouter/google/gemini-3.5-flash`, `openrouter/z-ai/glm-5.3-flash`, `perplexity/sonar`,
  `perplexity/sonar-pro`; DeepSeek smoke-test → `200`.
- Заведена **новая** credential `metapromt_openai` в БД (ключ project-scoped из OpenAI-UI, проверен
  `GET https://api.openai.com/v1/models` → `200`). В БД хранится зашифрованным (плейнтекста нет),
  в `.env`/`config.yaml` отсутствует.
- Добавлены OpenAI-модели по credential `metapromt_openai` (источник — код платформы `D:\DEV\platform`):
  `gpt-5.5`, `gpt-5.4-mini`, `gpt-5.4-nano`, `gpt-5.2`, `whisper-1`, `text-embedding-3-large`,
  `text-embedding-3-small`. Все добавлены через `POST /model/new` → `200`.
- Удалена `deepseek-v4-pro` (deprecated) — `POST /model/delete` → `200`.

**Статус OpenAI на 23.11.2026:** вызовы доходят до OpenAI и принимают модели, но возвращают
`429 insufficient_quota — "You have no credits remaining"`. То есть ключ и модели рабочие, но на
аккаунте OpenAI **нулевой баланс** — нужно пополнить. После пополнения возможен «карантин» из-за
429: снять пересозданием контейнера (`docker compose up -d --force-recreate litellm`) или истечением
cooldown.

`codoai`:

- Из всех `.env*` удалены токены `sk-proj-…` (6 файлов), права `600`.
- Сервисы `codoai_3keys_be`, `codoai_corp_be`, `codoai_plegkody_be` **остановлены и сняты из автозапуска**
  (`systemctl stop/disable`). Файлы и репозитории не удалялись.

Безопасность:

- Добавлен fail2ban jail `nginx-401-generic` (`/etc/fail2ban/jail.d/nginx-401-generic.conf`,
  filter `nginx-401`, `logpath=/var/log/nginx/access.log`, `maxretry=25`, `findtime=300`,
  `bantime=3600`) — банит общий 401-скан на `codoproject.ru`, а не только vhost `llm.*`.

## 5. Хранение ключей только в БД — как это работает

Механизм уже используется:

- `STORE_MODEL_IN_DB=True` — LiteLLM читает модели из `LiteLLM_ProxyModelTable`.
- Ключ провайдера — отдельная запись в `LiteLLM_CredentialsTable` (значения зашифрованы),
  модель ссылается на неё полем `litellm_credential_name`.
- DeepSeek (`deepseek_metapromt_1`) и Perplexity (`metapromt_perplexity`) — ровно так и настроены;
  в `.env`/`config.yaml` их ключей нет.

Что всё же остаётся в `.env` (bootstrap, без него LiteLLM не стартует): `LITELLM_MASTER_KEY`,
`DATABASE_URL`, `REDIS_*`, `STORE_MODEL_IN_DB`, `LITELLM_JWT_SECRET`, `UI_*`.

**На что влияет:** при таком подходе ключ не лежит в файлах, которые читает кто угодно; но он
расшифровывается из дампа БД, если известен способ шифрования. Поэтому критично задать
`LITELLM_SALT_KEY` (см. открытые задачи) и держать `.env` в `600`.

## 6. Открытые задачи (TODO)

- [ ] **Пополнить баланс OpenAI** — сейчас API отвечает `429 "no credits remaining"`, поэтому
      OpenAI-модели настроены, но не отвечают. После пополнения — снять карантин (пересоздать
      контейнер или дождаться cooldown).
- [x] **OpenAI-модели из кода платформы добавлены** (23.11.2026): `gpt-5.5`, `gpt-5.4-mini`,
      `gpt-5.4-nano`, `gpt-5.2`, `whisper-1`, `text-embedding-3-large`, `text-embedding-3-small`
      (credential `metapromt_openai`). Источник: `be/src/core/agent_llm_models.py`,
      `ui/src/ui/constants/agentLlmModels.ts`, `documentCallSummaryDefaults.ts`,
      `services/workflows/...`, `openai_whisper_provider.py`, `openai_sellable_item_embeddings_v1.py`.
- [ ] **Платформа всё ещё ссылается на `deepseek-v4-pro`** — модель удалена из LiteLLM как deprecated,
      но осталась в `agent_llm_models.py` / `agentLlmModels.ts` / `content_generation_llm_models.py`.
      Выбор её в UI будет падать — убрать из кода платформы.
- [ ] **В OpenAI-проекте** выставить лимит по моделям + monthly budget + алерты (после пополнения).
- [ ] **Удалить деактивированные `codoai`-проекты** — сейчас только остановлены (не используются).
      Удалить код/сервисы/каталоги, когда подтвердится, что они не нужны.
- [ ] **`LITELLM_SALT_KEY`** — задать собственный сильный SALT; требует повторного ввода ВСЕХ
      credentials (DeepSeek/Perplexity/OpenAI) в один заход, иначе существующие перестанут
      расшифровываться.
- [ ] **Бюджеты виртуальных ключей LiteLLM** — у клиентских ключей сейчас `models={*}`, `max_budget=NULL`
      (неограниченно). Проставить `max_budget` + `budget_duration`, сузить набор моделей.
- [ ] **Привилегии `dgutman`** — `sudo NOPASSWD: ALL` + собственный SSH-ключ. Убрать/понизить.
- [ ] Проверить легитимность root-ключа `presentstan@codoproject.ru` в `/root/.ssh/authorized_keys`.
- [ ] Периодическая сверка расходов OpenAI ↔ LiteLLM и ротация ключей (по решению оператора — позже).

## 7. Разница между `dgutman` и `presentstan`

- `dgutman` — **локальный пользователь ОС** (`/home/dgutman`, shell `/bin/bash`, SSH-ключ
  `gluush@gmail.com`) с правом `sudo NOPASSWD: ALL`, т.е. полный root без пароля, но действия
  атрибутируются пользователю `dgutman` в логах sudo.
- `presentstan@codoproject.ru` — **не пользователь ОС**, а комментарий к публичному ключу в
  `/root/.ssh/authorized_keys`. Это прямой вход под `root` (без sudo и без отдельной учётки),
  поэтому фактически шире и хуже атрибутируется.

## 8. Проверки

```bash
# LiteLLM: список моделей (ожидаем только deepseek/openrouter/perplexity)
ssh -A -o RemoteCommand=none ruvds-de "curl -s http://127.0.0.1:4000/model/info \
  -H \"Authorization: Bearer \$(grep -m1 '^LITELLM_MASTER_KEY=' /srv/litellm/.env | cut -d= -f2-)\""

# В .env не должно остаться провайдерских ключей
ssh -A -o RemoteCommand=none ruvds-de "cut -d= -f1 /srv/litellm/.env"

# Секреты не читаются другими пользователями
ssh -A -o RemoteCommand=none ruvds-de "stat -c '%a %U:%G %n' /srv/litellm/.env /srv/codoai_*/be/.env.production"

# fail2ban generic jail
ssh -A -o RemoteCommand=none ruvds-de "fail2ban-client status nginx-401-generic"

# Порт 4000/5432 закрыты снаружи (с рабочей станции)
curl.exe -s -o NUL -w "%{http_code}" --connect-timeout 6 http://195.133.94.48:4000/health   # 000
```
