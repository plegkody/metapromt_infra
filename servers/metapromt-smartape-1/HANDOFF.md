# HANDOFF — передача работ по серверу smartape-1 (metapromt.ru)

> Документ для другого агента/сессии, чтобы продолжить настройку без потери контекста.
> Читать вместе с `server.md` (этот же каталог) и `docs/full_bootstrap_runbook.md`.

## 1. Что делаем (суть)

Разворачиваем **новый продуктивный** сервер MetaPromt на SmartApe — hostname `metapromt.ru`,
алиас в репозитории `smartape-1`, IP `91.219.151.244`. Прежний прод `metapromt.com`
(84.252.143.236) становится **тестовым** сервером и сейчас недоступен из-за аварии у оператора.

На новом сервере поднимаем **два контура**:
- **prod** — `portal.metapromt.ru`, `langfuse.metapromt.ru`, `n8n.metapromt.ru`;
- **test** — `portal.test.metapromt.ru`, `langfuse.test.metapromt.ru`, `n8n.test.metapromt.ru`.

Контуры изолированы (отдельные контейнеры/БД/сети и **разные порты**). Сайт `metapromt.ru`
(CS-Cart, статьи) на другом хостинге — **не мигрируем** (отдельная будущая задача).

## 2. Где что лежит (репозиторий)

Корень: `D:\DEV\metapromt_infra` (git).

| Что | Путь |
|---|---|
| Правила проекта (читать первым) | `AGENTS.md` |
| **Серверная карточка (читать ПЕРЕД любой операцией)** | `servers/metapromt-smartape-1/server.md` |
| **Runbook (со «Статусом прохождения»)** | `servers/metapromt-smartape-1/docs/full_bootstrap_runbook.md` |
| План контуров и портов | `servers/metapromt-smartape-1/docs/contours_and_ports.md` |
| Секреты (git-ignored, НЕ читать в чат) | `secrets/metapromt-smartape-1.env` |
| Инструменты SSH/секретов | `tools/ssh.py`, `tools/env.py`, `common/env.py` |

## 3. Как подключаться

- **Ключ:** `~/.ssh/plegkody2` (тот же, что для `metapromt.com`); уже загружен в ssh-agent.
- **Основной способ:** `ssh smartape-1 "команда"` → пользователь `plegkody` (в `sudo`, без пароля).
  Алиас настроен в `~/.ssh/config`.
- **Root по ключу:** `ssh root@91.219.151.244`.
- **Через инструмент репозитория** (пароль из env): `python tools/ssh.py smartape-1 "команда"`.
- Вход по паролю пока **включён** — не отключать без явного указания оператора.

## 4. Навыки (skills)

- `metapromt-smartape-1` — новый навык для этого сервера (`~/.cursor/skills/metapromt-smartape-1`).
- `metapromt-vm-ru-1` — старый прод (шаблон структуры/команд); карточка и документы в архиве:
  `servers/_archive/metapromt-vm-ru-1/`.
- `platform-tasks` — задачи.

## 5. Письмо/реквизиты провайдера

Письмо SmartApe «Виртуальный сервер (VPS) подключён»: VM `metapromt-smartape-1` (id 95173),
панель VMmanager — https://vps.smartape.net. Реквизиты уже перенесены в серверную карточку и в
`secrets/metapromt-smartape-1.env`. Исходное письмо — у оператора (в репозитории не хранится).

## 6. Задачи (локальный блокнот platform-tasks)

Прод `metapromt.com` недоступен → навык работает в **режиме local**. Корень блокнота:
`D:\METAPROMPT\WORK\Tasks`. CLI:
`python C:\Users\plegk\.agents\skills\platform-tasks\platform_tasks.py --target local <local-list|local-get|local-note> ...`

| Номер | Задача | Статус |
|---|---|---|
| loc:1c8cdc08 | Bootstrap прод-сервера metapromt.ru на SmartApe (родитель) | in_progress |
| loc:4fca5614 | SSH-доступ по ключу plegkody2 | done |
| loc:ee060970 | Перенести и адаптировать runbook | done |
| loc:4dcdfdf7 | DNS-записи metapromt.ru → 91.219.151.244 | done |
| loc:b6a63f9d | Развернуть n8n и тестовый контур | todo |
| **loc:76629551** | **Прохождение full_bootstrap_runbook (prod + test)** | **in_progress — ОСНОВНАЯ задача** |

`local-get local:76629551` (маркер отображается как `loc:76629551`).

## 7. Текущее состояние

- **Сделано:** ключевой SSH-доступ; инвентаризация; адаптация runbook; DNS (все 6 поддоменов
  резолвятся → 91.219.151.244).
- **Сервер пустой:** Ubuntu 26.04 LTS (kernel 7.0), 12 vCPU / 62 GiB RAM / 500 GB, swap 0,
  слушает только `sshd :22`. **Приложения не установлены.**
- Apex `metapromt.ru` и `www` → `185.179.190.68` (старый сайт CS-Cart) — не трогаем.

## 8. Следующие шаги (по runbook; prod, затем test)

1. **§1** Базовые пакеты ОС (`curl ca-certificates gnupg git unzip rsync openssl`).
2. **§2** Nginx + Certbot.
3. **§4** Docker Engine + Compose plugin.
4. **§5** PostgreSQL + Apache AGE (порт 5455, localhost-only).
5. **§6** Langfuse (self-hosted, Docker).
6. **§7** Клонирование репозитория `metapromt_platform`.
7. **§8** Backend (FastAPI, venv, systemd) + UI (React/Vite, §7.5) + автодеплой (§7.6).
8. **§9–§10** Финальные проверки и post-deployment шпаргалка.
9. **n8n** — отдельный шаг (в runbook раздела нет): поднять prod и test n8n.
10. **Тестовый контур** — по `contours_and_ports.md` (изоляция портов).

WordPress (бывший §3), PHP-FPM и MariaDB **исключены** из runbook — на этом сервере не используются.

## 9. Правила ведения работы (обязательно)

- Перед любой операцией на сервере — читать `servers/metapromt-smartape-1/server.md`.
- После **каждого** изменения на сервере — запись в «Журнал изменений» карточки (MSK, кто, под
  каким пользователем, что и результаты команд).
- Каждый шаг runbook: маркер `>>>DONE <дата>` в теле файла + обновить таблицу «Статус прохождения»
  + запись в журнал задачи `loc:76629551`.
- Секреты **никогда** не выводить в чат; читать их только через `tools/env.py` / `common/env.py`.

## 10. Гочи / нюансы

- OS **Ubuntu 26.04**, а не 22.04 — сверять имена/версии пакетов (`php-fpm`, `node` source,
  `postgres`).
- **Два контура:** разные compose-проекты/сети и УНИКАЛЬНЫЕ host-порты (см.
  `contours_and_ports.md`) — иначе конфликты портов.
- certbot/nginx пройдут только при валидном DNS (уже есть).
- Прод `metapromt.com` недоступен → задачи ведутся локально; выгрузка на прод — позже.
- Парольный SSH не отключать без явного указания.

## 11. Первые шаги нового агента (quick start)

1. Прочитать `AGENTS.md`, `servers/metapromt-smartape-1/server.md` и этот файл.
2. Проверить доступ: `ssh smartape-1 "hostname; uname -a; sudo -n whoami; ss -tlnp"`.
3. Открыть основную задачу: `python C:\Users\plegk\.agents\skills\platform-tasks\platform_tasks.py --target local local-get local:76629551`.
4. Начать §1 runbook (`servers/metapromt-smartape-1/docs/full_bootstrap_runbook.md`) и дальше по списку из §8.
