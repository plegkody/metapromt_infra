# Карточка сервера — plegkody-ru-yandex-vm-1 (Yandex Cloud, восстановление копии `metapromt.com`)

> Единый источник правды об этом сервере. **Перед любой операцией на сервере читай этот файл.**
> После любого изменения на сервере — дополняй секцию «Журнал изменений» (дата/время, кто сделал,
> под каким пользователем, что именно изменилось и что показали команды).
>
> Конкретные адреса — только в глобальном реестре `~/.config/opencode/servers.yaml` (ключ
> `plegkody-ru-yandex-vm-1`). Здесь адреса приведены для удобства чтения карточки.

## 1. Общая информация

| Параметр | Значение |
|---|---|
| Алиас в репозитории | `plegkody-ru-yandex-vm-1` (registry key `plegkody-ru-yandex-vm-1`) |
| Имя VM у провайдера | `plegkody-ru-yandex-vm-1` (instance id `fhmkev6i4b15oaqk05ap`) |
| Описание в консоли | «Legkodymov.pro main VM» |
| Провайдер | Yandex Cloud (RU), зона `ru-central1-a` |
| Роль | **чистая ВМ для восстановления резервной копии прежнего прода `metapromt.com`** и извлечения данных; не прод и не тест |
| Создана | 03.12.2026, 19:30 (по консоли Yandex) |
| Статус | Running; восстановление Cloud Backup `metapromt.com` от 07.10.2026 **завершено**, ВМ перезапущена — **весь восстановленный стек стартовал и работает** (`metapromt-api`, `metapromt-worker`, nginx, docker: n8n, Langfuse, `metapromt-age`). SSH-канал поднят, доступ проверен |
| Конфигурация | Intel Ice Lake, 2 vCPU (гарантированная доля 100%), 8 GiB RAM, диск 160 GiB |
| ОС | Ubuntu 22.04 LTS (Marketplace-образ «Ubuntu 22.04 LTS OS Login»); доступ по OS Login **выключен** |
| Стоимость | 5 579,65 ₽ (тариф «Free») |
| Сервисный аккаунт | `main` |
| Доступ к серийной консоли | разрешён |
| Политика обслуживания | по умолчанию |

**Паритет с прежним продом.** По ресурсам и ОС ВМ полностью повторяет погибший `metapromt.com`
(реестровый ключ `metapromt-old-prod`, карточка `servers/metapromt-vm-ru-1/`): 2 vCPU / 8 GiB /
160 GiB / Ubuntu 22.04. Это позволяет развернуть/восстановить на ней тот же стек, что был на `.com`.

## 2. Доступ

| Способ | Реквизиты |
|---|---|
| SSH через канал (основной) | `ssh plegkody-ru-yandex-vm-1 "..."` — постоянный SSH-канал (`ssh-channel`, loopback `127.0.0.6:22022`); поднимается `python C:\Users\plegk\.config\opencode\skill\ssh-channel\channel.py ensure plegkody-ru-yandex-vm-1` |
| Прямой вход | `ssh plegkody-vm-1` → пользователь `plegkody`, порт 22, ключ `~/.ssh/plegkody2` (**тот же ключ, что был у `metapromt.com`**). Эквивалент: `ssh -i ~/.ssh/plegkody2 plegkody@89.169.133.0` |
| SSH-алиасы в `~/.ssh/config` | `plegkody-vm-1` — прямой адрес `89.169.133.0`; `plegkody-ru-yandex-vm-1`, `plegkody.ru-yandex-vm-1`, `yandex-vm-1` — имена канала (управляются `channel.py ensure`) |
| Пароль | в `secrets/plegkody-ru-yandex-vm-1.env` (`SSH_PASSWORD`, если задан). |
| Серийная консоль | разрешена в консоли Yandex Cloud (аварийный доступ). |
| Восстановление доступа | по инструкции Yandex Cloud для утери SSH-ключа (метаданные `ssh-keys` / серийная консоль). |

**Проверка на 03.12.2026 (после перезапуска ВМ):** доступ работает — `ssh plegkody-vm-1` (и через
канал `ssh plegkody-ru-yandex-vm-1`) → пользователь `plegkody`, `sudo -n` без пароля. Все сервисы
восстановленного контура активны: `metapromt-api` (uvicorn `127.0.0.1:8000`), `metapromt-worker`,
nginx, docker-стек (n8n `127.0.0.1:5678`, Langfuse `:3000`, `metapromt-age` `:5455`, Langfuse PG
`:5432`). Публично слушают `80`, `443`, `3000`, `9090`; `ufw` **выключен**.

## 3. Сеть

| Параметр | Значение |
|---|---|
| Внутренний FQDN | `plegkody-ru-yandex-vm-1.ru-central1.internal` |
| Внутренний IPv4 | `10.128.0.21` |
| Публичный IPv4 | `89.169.133.0` — **статический** (оператор перевёл с динамического 03.12.2026) |
| Подсеть | `default-ru-central1-a` |
| Группа безопасности | `default-sg-enfpv7sos6clbkqijp8s` |
| Cloud Backup | подключён, политика «Default daily» |

> **Канал SSH.** В `servers.yaml` объявлен блок `channel:` (loopback `127.0.0.6`, порт `22022`,
> форварды `15432→5455` (БД `metapromt-age`), `15433→5432` (Langfuse PG), `18000→8000` (Portal API),
> `13000→3000` (Langfuse), `15678→5678` (n8n)). Поднимается командой
> `python C:\Users\plegk\.config\opencode\skill\ssh-channel\channel.py ensure plegkody-ru-yandex-vm-1`
> (окно `SSH channel plegkody-ru-yandex-vm-1`). Имена в hosts-файле для не-SSH инструментов
> (`psql -h plegkody-ru-yandex-vm-1 -p 15432`) уже добавлены через `channel.py install-hosts`.

## 4. Назначение и контекст восстановления

- ВМ создана, чтобы **поднять резервную копию прежнего прода `metapromt.com` (Cloud Backup от
  07.10.2026)** и извлечь из неё нужные данные (БД, файлы) для миграции на текущий прод `metapromt.ru`.
- Связанная задача: **#955** «Миграция исторических данных со старого прода metapromt.com на новый
  metapromt.ru».
- Безопасная последовательность обращения с поднятым контуром (чтобы он не начал работать «вторым
  продом» и не создал дубли/эхо) описана в SOP:
  `servers/metapromt-vm-ru-1/docs/old_server_activation_scenario.md`
  (ветка `docs/old-server-activation-scenario`).
- Подробности текущего восстановления и дальнейших шагов — `docs/restore_and_activation.md`.

### Ключевое отличие от старого сервера

DNS `.com` (`metapromt.com`, `portal.metapromt.com`, `n8n.metapromt.com`,
`langfuse.metapromt.com`) по-прежнему указывает на **старый IP** `84.252.143.236`, а **не** на эту
ВМ. То есть эта ВМ из интернета по именам `.com` недоступна — периметр `.com` на неё не ведёт.
Но у неё есть собственный публичный IP и исходящий доступ в интернет, поэтому после подъёма
сервисов риск «живого» поведения (n8n-вебхуки, worker, рассылки, интеграции) остаётся тем же, что
описан в SOP. Применять SOP: **первым делом n8n → worker/api → интеграции**, Postgres оставлять.

## 5. Ограничения / риски

- **Не прод и не тест.** Только источник данных для миграции; сервисы приложения держать
  остановленными (см. SOP), наружу не публиковать.
- **Сервисы остановлены и сняты с автозапуска** (03.12.2026, SOP Шаг 1): `metapromt-worker`,
  `metapromt-api`, `nginx`, `php8.1-fpm`, `mariadb` — stop + disable; docker `n8n` и весь стек
  Langfuse — остановлены, `restart=no`. Всё вместе с интеграциями (`active=0`) означает, что контур
  больше не «говорит» наружу. **Единственное, что осталось работать, — контейнер `metapromt-age`
  (Postgres + AGE, порт 5455)** для выгрузки данных; его автозапуск тоже снят (`restart=no`), т.е.
  после ребута его нужно поднимать вручную.
- Публично слушает только `22` (sshd); 80/443/3000/9090 закрыты. `ufw` выключен.
- `metapromt-age` — единственный работающий контейнер; cron `backup-n8n.sh` (pg_dump БД `n8n`,
  03:20) остаётся и работает через `metapromt-age` (сервисы не запускает).
- Группа безопасности `default-sg-...` — стандартная; при «живом» старте проверить, что наружу не
  открыты 80/443/8000/3000/5678.
- OS Login выключен: учёт SSH-ключей — вручную (метаданные `ssh-keys` / `authorized_keys`).

## 6. Журнал изменений

| Дата/время (MSK) | Кто | Пользователь | Что изменилось |
|---|---|---|---|
| 03.12.2026 | агент | локально (репо) | Заведён сервер в реестре (`servers.yaml`, ключ `plegkody-ru-yandex-vm-1`) и в структуре репозитория: созданы `servers/plegkody-ru-yandex-vm-1/server.md`, `env.example`, `docs/restore_and_activation.md`. Зафиксированы параметры из консоли Yandex Cloud. |
| 03.12.2026, ~20:30 | агент | локально (репо) | Оператор перевёл публичный IP в статический (`89.169.133.0`) и подтвердил тот же SSH-ключ, что у `metapromt.com` (`plegkody2`). Добавлены `ssh_alias: plegkody-vm-1` (Host-блок в `~/.ssh/config`) и блок `channel:` (loopback `127.0.0.6:22022`). Заодно устранено повреждение `~/.ssh/config` (2265 ведущих NUL-байт). |
| 03.12.2026, 20:51 MSK | агент | plegkody (через канал) | Оператор перезапустил ВМ — сервисы поднялись. Проверен вход `ssh plegkody-vm-1` и канал `ssh plegkody-ru-yandex-vm-1`: `[UP]` SSH + все форварды. Форвард БД исправлен: платформенная БД `metapromt-age` слушает `127.0.0.1:5455`, поэтому `15432→5455` (добавлен `15433→5432` — Langfuse PG). Инвентаризация: `metapromt-api`/`metapromt-worker`/nginx активны, docker: n8n, Langfuse, metapromt-age; БД `metapromt` — 53 организации, `integrations_active=104/109`, размер 1.27 GB; публично слушают 80/443/3000/9090, `ufw` выключен. **Контур «живой» — требуется остановка n8n/worker/api по SOP.** |
| 03.12.2026, 21:05 MSK | агент | plegkody (через канал) | По указанию оператора деактивированы **все интеграции всех 53 организаций** (главных и подчинённых) на восстановленном контуре: `UPDATE metapromt.integrations SET active=false, updated_at=now() WHERE active` — было 104 активных, стало 0. Снимок до изменения: `docs/data/integrations_active_before_2026-12-03.csv`; порядок и откат — `docs/integrations_deactivated_2026-12-03.md`. Боевой `metapromt-prod` не затрагивался. `metapromt-worker`/n8n пока работают — остановка по SOP Шаг 1 ещё не выполнялась. |
| 03.12.2026, 21:15 MSK | агент | plegkody (через канал) | По указанию оператора остановлены и сняты с автозапуска все сервисы приложения: `metapromt-worker`, `metapromt-api`, `nginx`, `php8.1-fpm`, `mariadb` (stop + disable); docker `n8n` и стек Langfuse остановлены, `restart=no`. Остался работать только `metapromt-age` (Postgres, порт 5455) для выгрузки — ему тоже снят автозапуск (`restart=no`). Публично слушает только 22. Cron `backup-n8n.sh` оставлен (pg_dump, сервисы не запускает). |
> ⚠️ Portal task #955 not updated: MCP login failed (SSL EOF / portal.metapromt.ru health timed out, 03.12.2026 21:20 MSK). Pending sync: post to #955 the 'SOP Шаг 1 done — all app services stopped and disabled, only metapromt-age running' update (same text as the 21:15 journal row).
