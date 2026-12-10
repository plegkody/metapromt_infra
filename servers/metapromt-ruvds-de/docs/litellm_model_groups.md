# LiteLLM v2 — группы моделей (metapromt-ruvds-de)

> Источник истины для списка моделей — **база LiteLLM v2** (`litellm_v2`), потому что
> `/srv/litellm2/config.yaml` содержит `model_list: []` и `store_model_in_db: true`:
> модели заводятся через Admin API и хранятся в БД. Этот документ фиксирует состав и
> правила добавления/изменения групп, чтобы конфигурация была воспроизводимой.
>
> Секреты (master key, пароль БД, ключи провайдеров) — в git-ignored
> `secrets/metapromt-ruvds-de.env`; в документе только имена credential'ов.

## 1. Группы моделей (на 10.12.2026)

| `model_name` (клиентский id) | Маршрут | Credential | Vision | Где используется |
|---|---|---|---|---|
| `deepseek-v4-flash` | нативный провайдер `deepseek` → `deepseek-v4-flash` | `deepseek_metapromt_1` | **нет** (картинки вырезаются — см. §3) | основной текст/чат, демо-стенды |
| `deepseek-v4-flash-vision` | OpenAI-совместимый passthrough → `openai/deepseek-flash` @ `https://api.deepseek.com` | `deepseek_metapromt_1` | **да** | распознавание изображений (Platform, дефолт) |
| `gpt-5.2`, `gpt-5.4-mini`, `gpt-5.4-nano`, `gpt-5.5` | OpenAI | (per-model credential) | да (проверено на 5.4-mini) | отдельные шаги/выборы модели |
| `openrouter/google/gemini-3.5-flash`, `openrouter/z-ai/glm-5.3-flash` | OpenRouter | (per-model credential) | да | ранее — vision; сейчас OpenRouter отдаёт 401 |
| `perplexity/sonar`, `perplexity/sonar-pro` | Perplexity | (per-model credential) | — | веб-поиск/исследование |
| `recraftv3`, `recraftv4_1`, `recraftv4_1_flash_v2` | Recraft | `metapromt_recraft` | — (генерация изображений) | генерация картинок |
| `text-embedding-3-large`, `text-embedding-3-small` | OpenAI embeddings | (per-model credential) | — | эмбеддинги |
| `whisper-1` | OpenAI audio | (per-model credential) | — | транскрипция аудио |

## 2. Как добавить/изменить группу (без рестарта, аддитивно)

LiteLLM v2 слушает Admin API только на `127.0.0.1:4001` (снаружи закрыт). Мастер-ключ
читается из `/etc/litellm2/secrets/master_key` (никогда не печатать).

`POST /model/new` — добавить группу (аддитивно: существующие группы не трогаются;
LiteLLM подхватывает модель из БД на лету, контейнер **не** перезапускается):

```json
{
  "model_name": "deepseek-v4-flash-vision",
  "litellm_params": {
    "model": "openai/deepseek-flash",
    "api_base": "https://api.deepseek.com",
    "litellm_credential_name": "deepseek_metapromt_1"
  },
  "model_info": {"mode": "chat", "supports_vision": true}
}
```

`POST /model/update` — изменить существующую; `POST /model/delete` (`{"id": "<id>"}`) — удалить.
`GET /model/info` — текущий состав (значения ключей маскируются).

**«Аддитивно и без рестарта»** = добавлена новая запись в таблицу моделей LiteLLM;
другие группы и их маршруты не менялись, рестарт контейнера не требовался, поэтому
обрыв обслуживания отсутствует. Влияние ограничено появлением нового клиентского id
`deepseek-v4-flash-vision`; всё остальное работает как прежде.

## 3. Уроки (важно)

- **Нативный провайдер `deepseek` в LiteLLM вырезает `image_url`-части сообщения.**
  Модель через него картинку «не видит». Для vision нужен OpenAI-совместимый
  passthrough: `provider=openai`, `api_base=https://api.deepseek.com`, upstream
  `deepseek-flash` (DeepSeek-V4.1-Flash-1017, Vision ✓).
- **Не отправлять DeepSeek-нативный параметр `thinking` через passthrough.** LiteLLM
  превращает его в top-level kwarg `AsyncCompletions.create(..., thinking=...)` и
  запрос падает с `500`. Vision-маршрут должен идти обычным OpenAI-запросом без
  `thinking`/`allowed_openai_params` (это учтено в Platform `model_routing`).

## 4. Проверка

Функциональная проверка (реальный вызов с тестовой картинкой синего треугольника):

```bash
# на prod, ключ берётся из be/.env (LITELLM_BASE_URL, LITELLM_VIRTUAL_KEY)
python /tmp/vision_probe.py deepseek-v4-flash-vision
# ожидаемо: "A blue triangle ..." (модель реально видит изображение)
```
