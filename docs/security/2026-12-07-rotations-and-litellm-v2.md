# Security actions — 07.12.2026 (SSH rotation, LiteLLM admin lockdown, v2)

Связанные задачи: #1732 (инцидент), #1733 (LiteLLM v2).

## 1. Ротация SSH-ключа оператора

- Новый ключ: `~/.ssh/plegkody_20261204` (ED25519), fingerprint
  `SHA256:jNqXDxfQZpODvHG5nraMD8ETRr9jH3ZQ6krQPeksqM4`, комментарий
  `plegkody@rotated-2026-12-04`. ACL приватного ключа — только пользователь.
- Добавлен и проверен на:
  - `metapromt-prod` (91.219.151.244): `plegkody` и `root`;
  - `metapromt-ruvds-de` (195.133.94.48): `root` и `plegkody`;
  - `plegkody-ru-yandex-vm-1` (89.169.133.0): `plegkody` и `root`;
  - `trendkey` (185.179.190.68, `v742201`): `plegkody` (sudo нет).
- Старые ключи удалены после проверки (бэкапы `authorized_keys.bak.20261207`):
  - `SHA256:pORa…` (`plegkody@gmail.com`) — с ruvds-de;
  - `SHA256:EwVc…` (`plegkody@codoproject.ru`) — с prod, yandex, trendkey.
- Проверка: старые ключи → `Permission denied (publickey)`; новые — ок.
- SSH-каналы: prod `127.0.0.1:22022`, ruvds-de `127.0.0.1:22023`,
  yandex `127.0.0.1:22024`, prod-test `127.0.0.1:22025` — все UP.

## 2. LiteLLM v1 — админ-API закрыт снаружи

- `/etc/nginx/sites-available/litellm.conf`: добавлены regex-location для
  `/credentials`, `/model*`, `/model_group*`, `/key*`, `/user*`, `/team*`,
  `/config*`, `/spend*`, `/global*`, `/cache*`, `/proxy*`, `/utils*`,
  `/scheduled_tests*`, `/audit*`, `/version`, а также `/v1/<то же>`.
  Правило: `allow 127.0.0.1; allow ::1; deny all;`.
- Публично остаётся `/v1/*` (основной API) и `/health`.
- Проверено с внешнего хоста: `/credentials`, `/model/info`, `/v1/model/info` → **403**;
  `/v1/models` → 401 (доступен, нужен ключ). Локально через nginx с master → 200.
- Бэкап: `/etc/nginx/sites-available/litellm.conf.bak.20261207_071732`.

## 3. `ruvds-ru-my` — архивирован

- `servers.yaml`: `status: archived`, `archived_at: 2026-12-07`, канал удалён.
- На `metapromt-ruvds-de` сняты правила UFW для `45.132.17.216` (full trust и 5432).

## 4. LiteLLM v2 — чистая параллельная установка

- Каталог: `/srv/litellm2`; контейнер `litellm2-litellm-1`; БД `litellm_v2` (отдельный
  пользователь `litellm_v2`); порт **127.0.0.1:4001**; Redis DB 1.
- Секреты: `/etc/litellm2/secrets/{master_key,salt_key,db_password}` (0600 root),
  передаются в контейнер через Docker `secrets:` и entrypoint-обёртку. В `.env`/git секретов нет.
- Образ: `ghcr.io/berriai/litellm:rollback-local` (известный рабочий; апгрейд версии — отдельно,
  чтобы не повторить прошлый неудачный «апгрейд поверх»).
- Миграция (без статистики — осознанное решение):
  - users 2, teams 20, virtual keys 88, models 15;
  - provider credentials **не мигрируются** (зашифрованы старой солью) — будут заведены заново
    после передачи ключей оператором;
  - модели пересозданы через `/model/new` из v1 `/model/info` (параметры без `api_key`).
- Проверки: `health/liveliness` 200; `/v1/models` 15; тестовый виртуальный ключ → 200.
- Админ-доступ к v2 — только через SSH-канал: `127.0.0.1:14001` (forward на сервере 4001).
- Публичный endpoint — `llm.codoproject.ru` (v2). `llm2.codoproject.ru` НЕ используется: на нём только 301 redirect на llm (TLS-сертификат выпущен 07.12.2026).
- Старый v1 **остановлен** после cutover; БД сохранена, дамп снят (см. §5).

## 5. Provider keys, cutover и остановка v1 (07.12.2026)

- Новые ключи провайдеров заведены **только в v2** как credentials:
  metapromt_openai, deepseek_metapromt_1, metapromt_perplexity (значения не логировались).
- Старые credentials удалены из v1 (DELETE /credentials/... → 200); старые ключи были отозваны оператором.
- Проверки: DeepSeek → 200, Perplexity → 200; OpenAI → **429 «no credits remaining»** (ключ валиден, на проекте нет средств).
- Nginx cutover: /v1/* → v2 (127.0.0.1:4001); админ/info/health/version — только 127.0.0.1 (снаружи 403); неизвестные публичные пути → 404.
- v1 (litellm-litellm-1) **остановлен**, БД litellm_db сохранена. Дамп:
  /root/secure_backups/litellm_db_v1_20261207.dump (602 431 960 B,
  sha256 5977d299a34fc3ff39742e51045ad2fc6b0f07c25fc6df35db4a2692fae12afe),
  локальная копия D:\METAPROMPT\backups\litellm_db_v1_20261207.dump (хеш совпал).
- llm2.codoproject.ru — только 301 redirect на llm (сертификат выпущен); второго API-эндпоинта нет. llm.codoproject.ru обслуживает /v1 через v2.

## 6. Финальное решение по endpoint (07.12.2026)

- Новый LiteLLM v2 оставлен на **llm.codoproject.ru**; переключения потребителей на llm2 нет.
- llm2.codoproject.ru — только 301 redirect на llm (сертификат выпущен); второго API-эндпоинта нет. llm.codoproject.ru обслуживает /v1 через v2.
- Проверено снаружи: llm/v1/models → 401; llm/credentials, llm/model/info, llm/health, llm/version → 403; llm/ → 404; TLS валиден.
- Проверено локально: llm/health, llm/credentials, llm/v1/models с master → 200.
- DeepSeek через публичный https://llm.codoproject.ru → **200**; OpenAI → 429 (нет кредитов).

## 7. Catch-all для wildcard DNS и проверка OpenAI (07.12.2026)

- Добавлен `00-default-deny.conf`: `default_server` на 80/443 для wildcard `*.codoproject.ru`.
  Неизвестные Host/SNI получают `444` (соединение закрывается); self-signed cert только для catch-all.
  Известные vhost'ы (`llm`, `llm2`, `metapromt.ru`, `codoproject.ru`, ...) не затронуты.
- Проверено: случайный поддомен → соединение закрыто (HTTP/HTTPS 000); `llm/v1/models` → 401;
  `llm2` → 301; `metapromt.ru` → 200.
- OpenAI после пополнения: `text-embedding-3-small` → **200**, `gpt-5.4-nano` → **200**.
  Доступность OpenAI восстановлена.

## 8. API whitelist, логирование и мониторинг (07.12.2026)

- **Whitelist `/v1` на `llm`:** разрешены только `127.0.0.1`, `::1`, `91.219.151.244`,
  `94.198.52.193` (IP продуктивного сервера); остальные — `deny all`.
  Проверено: локальный IP → **403**; с прода без ключа → 401, с ключом платформы (`LITELLM_VIRTUAL_KEY`) → **200**.
- **Логи API:** выделенный `access_log /var/log/nginx/litellm_access.log` (client IP, status, path);
  в логе видны 403 локального IP, 401/200 с прода. Логротация nginx стандартная.
- **fail2ban:** jails `nginx-401-generic`, `nginx-liteLLM-401`, `nginx-liteLLM-admin`, `sshd`, `exim-isp`.
  В `ignoreip` LiteLLM-jails включены `91.219.151.244`, `94.198.52.193`, docker-подсети и loopback —
  прод не будет забанен своими же 401. На момент проверки в admin-jail было 8 забаненных сканеров.
- **SSH:** journald/auth.log + fail2ban sshd; за 24 ч 82 успешных входа, ~79.9k неуспешных попыток.
- **auditd v2:** добавлены правила на `/etc/litellm2/secrets` (`litellm2_secrets`),
  `/srv/litellm2/docker-compose.yml`, `/srv/litellm2/config.yaml`; чтение секрета фиксируется.
- **Ежедневный отчёт API:** `/etc/cron.daily/litellm-api-report` → `/var/log/litellm_api_daily.log`
  (топ IP, 401/403, 5xx).
- **Рабочая машина:** удалены старые v1-секреты `secrets/metapromt-ruvds-de.env`,
  `skills/metapromt-litellm-spend/.env`, `skills/metapromt-litellm-restart/.env`.
- **Старые SSH-ключи:** на `metapromt-prod` и `metapromt-ruvds-de` в `authorized_keys` только новый
  ключ `jNqX…`; отпечатки `pORa…`/`EwVc…` отсутствуют.

## 9. Решение по образу LiteLLM (07.12.2026)

- v2 **оставлен на `rollback-local`** по решению оператора; апгрейд образа сейчас **не выполняется**.
- Причина: переустановка на тот же образ была ошибкой согласования; оператор решил не обновлять сейчас.
- Будущий апгрейд — только отдельным окном, с бэкапом БД, проверкой и откатом, после явного согласования.

## 10. Recraft credential и инцидент #1745 (07.12.2026)

- Причина 500 при генерации обложки: после миграции на v2 модели Recraft остались без provider key
  (inline-ключ старой v1 при переносе моделей не сохранялся; в v2 были только OpenAI/DeepSeek/Perplexity).
- Создан credential `metapromt_recraft`; привязан к `recraftv3`, `recraftv4_1`, `recraftv4_1_flash_v2`.
- Проверка `/v1/images/generations` (`recraftv4_1_flash_v2`, 16:9, b64_json) → **200**.
- Повтор шага 25814: run **7419** — `finished`; файл **30074**; контент-айтем **1050** →
  `awaiting_publication`.
- Создана связанная задача **#1752** — сохранять тело ответа LiteLLM-прокси в ошибке шага.
- Временный файл ключа на сервере уничтожен, локальная копия удалена; значение не логировалось.

