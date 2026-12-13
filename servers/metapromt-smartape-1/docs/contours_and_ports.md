# Контуры и порты — smartape-1 (metapromt.ru)

На сервере поднимаются **два контура** — продуктивный (`prod`) и тестовый (`test`).
В каждом: **портал** (FastAPI + UI), **Langfuse** (self-hosted) и **n8n**.
Контуры полностью изолированы: свои контейнеры, свои тома/БД, свои docker-сети и **свои порты**.

> Правило: наружу публикуется только nginx (`:80`/`:443`). Все приложения и БД слушают
> **только `127.0.0.1`** на своём порту.

## Домены

| Контур | Портал | Langfuse | n8n |
|---|---|---|---|
| prod | `portal.metapromt.ru` | `langfuse.metapromt.ru` | `n8n.metapromt.ru` |
| test | `portal.test.metapromt.ru` | `langfuse.test.metapromt.ru` | `n8n.test.metapromt.ru` |

`metapromt.ru` (apex) на время не трогаем — там сейчас сайт (CS-Cart) на другом хостинге.

## Структура каталогов

```
/srv/metapromt/
├── prod/
│   ├── postgres/     # Postgres + Apache AGE (портал)
│   ├── langfuse/     # docker-compose + .env (Langfuse)
│   └── n8n/          # docker-compose + .env (n8n)
├── test/
│   ├── postgres/
│   ├── langfuse/
│   └── n8n/
├── repos/metapromt_platform/   # код (один checkout; контуры выбираются окружением)
└── storage/                    # файлы/бэкапы организаций
```

## Распределение портов (host, только 127.0.0.1)

| Компонент | prod | test | Примечание |
|---|---|---|---|
| FastAPI (портал, backend) | `8000` | `8001` | `metapromt-api` / `metapromt-api-test` |
| Langfuse web | `3000` | `3001` | |
| Langfuse worker | `3030` | `3031` | |
| n8n | `5678` | `5679` | |
| Postgres + AGE (портал) | `5455` | `5456` | внутри 5432 |
| Langfuse Postgres | `5432` | `5433` | |
| Langfuse Redis | `6379` | `6380` | |
| Langfuse ClickHouse (HTTP) | `8123` | `8124` | |
| Langfuse ClickHouse (native) | `9000` | `9001` | |
| Langfuse MinIO (S3 API) | `9010` | `9011` | внутри 9000 |
| Langfuse MinIO (console) | `9020` | `9021` | внутри 9001 |

Публичные: только nginx `80`, `443` (и `22` ssh). Всё остальное — `127.0.0.1`.

## Firewall (UFW)

Хост-файрвол UFW **активен** и включается при загрузке. Правила — «как код»
(`scripts/firewall_setup.sh`); ожидаемая политика — `servers.yaml` → `firewall:`
(ключи `metapromt-prod` / `metapromt-smartape-1-test`).

- default `deny incoming` / `allow outgoing`;
- разрешены входящие: `22/tcp` (rate-limit), `80/tcp`, `443/tcp`;
- `IPV6=yes` (правила применяются и к IPv6), `DEFAULT_FORWARD_POLICY="ACCEPT"` (совместимость с Docker);
- всё остальное закрыто.

Дополнительно: `fail2ban` (jail `sshd`); sshd и nginx переведены на IPv4-only
(`ssh.socket` без `[::]:22`, из nginx убран `listen [::]:80`).
Подробности, обоснование и трекер задач — `docs/security.md`.

## Docker: изоляция контуров

- **Разные compose-проекты** (`-p mp-prod`, `-p mp-test` или отдельные каталоги) → разные docker-сети
  и разные контейнеры с одинаковыми внутренними именами (`minio`, `redis`, `clickhouse` и т.п.).
- В `docker-compose.yml` тестового контура **перепривязать host-порты** из таблицы выше
  (внутренние порты контейнеров остаются стандартными).
- Тома/данные — по каталогам `prod/` и `test/`, чтобы БД не пересекались.
- Один общий `metapromt_platform` checkout; контур backend выбирается через отдельные `.env`
  и отдельные systemd-юниты (`metapromt-api` / `metapromt-api-test`).

### LimitNOFILE для backend-юнитов (обязательно)

Оба backend-юнита (`metapromt-api` и `metapromt-api-test`) ДОЛЖНЫ иметь лимит открытых
дескрипторов `65536`. Дефолт systemd (`DefaultLimitNOFILE=1024:524288`) даёт **soft-лимит 1024**,
которого не хватает: при накоплении/утечке открытых соединений (например, к LiteLLM) процесс
упирается в 1024 fd и портал перестаёт отвечать (инцидент [#115], задача [#134]).

Закрепляется drop-in'ом (идемпотентно, переживает пересборку и не трогает unit-файл):

```bash
for u in metapromt-api metapromt-api-test; do
  sudo mkdir -p /etc/systemd/system/${u}.service.d
  printf '[Service]\nLimitNOFILE=65536\n' | sudo tee /etc/systemd/system/${u}.service.d/limits.conf
done
sudo systemctl daemon-reload
sudo systemctl restart metapromt-api metapromt-api-test
```

Проверка — soft/hard лимит у работающего процесса:

```bash
for u in metapromt-api metapromt-api-test; do
  p=$(systemctl show $u -p MainPID --value)
  printf '%s: ' "$u"; awk '/Max open files/{print $4, $5}' /proc/$p/limits
done
# ожидаемо: 65536 65536
```

### Остановка backend-юнитов (обязательно)

Остановка должна быть короткой и без SIGKILL. Долгоживущий SSE-поток
(`GET /organizations/{id}/events/stream`) ранее заставлял uvicorn ждать закрытия соединений до
`TimeoutStopSec` (дефолт 90 с), после чего systemd убивал процесс (задача [#160]). Теперь:

- приложение само будит SSE-потоки по SIGTERM (код), поэтому штатная остановка ~1–2 с;
- в `ExecStart` API-юнита — `--timeout-graceful-shutdown 15` (uvicorn через 15 с закрывает
  остальные зависшие соединения и выходит штатно);
- в юните — `TimeoutStopSec=25` (страховка systemd вместо 90 с).

В split-режиме (обязателен для prod и test) оба параметра пишет `scripts/worker_split.sh` в
drop-in `/etc/systemd/system/<API_SERVICE>.service.d/split.conf`; для combined-режима они должны
быть в самом unit-файле (см. runbook §7.3). Проверка:

```bash
for u in metapromt-api metapromt-api-test; do
  printf '%s: ' "$u"; systemctl show "$u" -p TimeoutStopUSec --value
done
# ожидаемо: 25s  25s

time sudo systemctl restart metapromt-api
# ожидаемо ~1-2 с; в journalctl нет "Waiting for connections to close" и "stop-sigterm timed out"
```

## Что проверить после развёртывания

```bash
sudo ss -lntp            # публично должны быть только :80/:443/:22; остальное — 127.0.0.1
sudo docker ps           # prod- и test-контейнеры, без конфликтов портов
curl -fsS http://127.0.0.1:8000/health   # prod backend
curl -fsS http://127.0.0.1:8001/health   # test backend
```
