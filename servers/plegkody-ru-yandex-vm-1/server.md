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

> **Локальный доступ через браузер и VPN.** Если на рабочей машине включён VPN `Happ` (`happ-xray`),
> трафик на `89.169.133.0` уходит в туннель (`tracert` показывает цель на 1-м хопе) и соединение к
> `:443` **нестабильно/зависает** — браузер не открывает `https://portal.metapromt.com`, хотя DNS
> отдаёт правильный IP. С внешних хостов портал стабильно отвечает 200. Решение: добавить
> `89.169.133.0` / `*.metapromt.com` в DIRECT (bypass) правила VPN либо временно отключить VPN;
> после — `ipconfig /flushdns`. Проверка: `curl.exe -s -o NUL -w "%{http_code}" https://portal.metapromt.com/` → `200`.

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
описан в SOP. По решению оператора (03.12.2026) SOP применён частично: **остановлен только n8n**,
интеграции всех организаций деактивированы, а сервисы самой платформы (`api`, `worker`, `nginx`,
Langfuse, Postgres) оставлены работать с автозапуском.

## 5. Ограничения / риски

- **Не прод и не тест.** Только источник данных для миграции; наружу как прод не публиковать.
- **Платформа работает целиком, с автозапуском** (по указанию оператора 03.12.2026): `metapromt-api`,
  `metapromt-worker`, `nginx`, `php8.1-fpm`, `mariadb` — active + enabled; docker-стек Langfuse —
  запущен, `restart=always`; `metapromt-age` (Postgres + AGE, `127.0.0.1:5455`) — запущен,
  `restart=unless-stopped`.
- **Остановлен только n8n** (и только он): контейнер `n8n` — `Exited`, `restart=no` (на ребуте не
  поднимется). Systemd-юнита n8n нет. Это исполнимое состояние после уточнения оператора.
- Интеграции всех организаций деактивированы (`active=0`, было 104/109) — платформа поднята, но
  исходящих действий из интеграций не выполняет. См. `docs/integrations_deactivated_2026-12-03.md`.
- Публично слушают `22`, `80`, `443`, `3000` (Langfuse), `9090` (MinIO); `ufw` выключен. DNS `.com`
  на эту ВМ не указывает, но по IP портал/сервисы доступны.
- Cron `backup-n8n.sh` (pg_dump БД `n8n`, 03:20) оставлен — сервисы не запускает, только дампит
  БД `n8n` через `metapromt-age`.
- **DNS `.com` переключён на эту ВМ** (03.12.2026, по указанию оператора): `metapromt.com`,
  `portal.metapromt.com`, `n8n.metapromt.com`, `langfuse.metapromt.com` → `89.169.133.0`. Портал и
  Langfuse отвечают 200 (сертификаты обновлены, действительны до 03.03.2027); n8n-домен резолвится,
  но n8n остановлен. **Публичная экспозиция**: восстановленный портал со старыми данными теперь
  доступен из интернета по `https://portal.metapromt.com` (интеграции при этом отключены).
- OS Login выключен: учёт SSH-ключей — вручную (метаданные `ssh-keys` / `authorized_keys`).

## 6. Журнал изменений

| Дата/время (MSK) | Кто | Пользователь | Что изменилось |
|---|---|---|---|
| 03.12.2026 | агент | локально (репо) | Заведён сервер в реестре (`servers.yaml`, ключ `plegkody-ru-yandex-vm-1`) и в структуре репозитория: созданы `servers/plegkody-ru-yandex-vm-1/server.md`, `env.example`, `docs/restore_and_activation.md`. Зафиксированы параметры из консоли Yandex Cloud. |
| 03.12.2026, ~20:30 | агент | локально (репо) | Оператор перевёл публичный IP в статический (`89.169.133.0`) и подтвердил тот же SSH-ключ, что у `metapromt.com` (`plegkody2`). Добавлены `ssh_alias: plegkody-vm-1` (Host-блок в `~/.ssh/config`) и блок `channel:` (loopback `127.0.0.6:22022`). Заодно устранено повреждение `~/.ssh/config` (2265 ведущих NUL-байт). |
| 03.12.2026, 20:51 MSK | агент | plegkody (через канал) | Оператор перезапустил ВМ — сервисы поднялись. Проверен вход `ssh plegkody-vm-1` и канал `ssh plegkody-ru-yandex-vm-1`: `[UP]` SSH + все форварды. Форвард БД исправлен: платформенная БД `metapromt-age` слушает `127.0.0.1:5455`, поэтому `15432→5455` (добавлен `15433→5432` — Langfuse PG). Инвентаризация: `metapromt-api`/`metapromt-worker`/nginx активны, docker: n8n, Langfuse, metapromt-age; БД `metapromt` — 53 организации, `integrations_active=104/109`, размер 1.27 GB; публично слушают 80/443/3000/9090, `ufw` выключен. **Контур «живой» — требуется остановка n8n/worker/api по SOP.** |
| 03.12.2026, 21:05 MSK | агент | plegkody (через канал) | По указанию оператора деактивированы **все интеграции всех 53 организаций** (главных и подчинённых) на восстановленном контуре: `UPDATE metapromt.integrations SET active=false, updated_at=now() WHERE active` — было 104 активных, стало 0. Снимок до изменения: `docs/data/integrations_active_before_2026-12-03.csv`; порядок и откат — `docs/integrations_deactivated_2026-12-03.md`. Боевой `metapromt-prod` не затрагивался. `metapromt-worker`/n8n пока работают — остановка по SOP Шаг 1 ещё не выполнялась. |
| 03.12.2026, 21:15 MSK | агент | plegkody (через канал) | По указанию оператора остановлены и сняты с автозапуска все сервисы приложения: `metapromt-worker`, `metapromt-api`, `nginx`, `php8.1-fpm`, `mariadb` (stop + disable); docker `n8n` и стек Langfuse остановлены, `restart=no`. Остался работать только `metapromt-age` (Postgres, порт 5455) для выгрузки — ему тоже снят автозапуск (`restart=no`). Публично слушает только 22. Cron `backup-n8n.sh` оставлен (pg_dump, сервисы не запускает). |
| 03.12.2026, 21:28 MSK | агент | plegkody (через канал) | **Уточнение оператора:** останавливать и снимать с автозапуска нужно только n8n; остальные сервисы платформы должны работать с автозапуском. Исправлено: `metapromt-worker`, `metapromt-api`, `nginx`, `php8.1-fpm`, `mariadb` — снова active + enabled; стек Langfuse запущен, `restart=always`; `metapromt-age` — запущен, `restart=unless-stopped`. Остановлен только `n8n` (`restart=no`). Интеграции остаются деактивированными (104 → 0). Публично: 22/80/443/3000/9090. |
> ✅ Portal task #955 updated 03.12.2026 21:07 MSK (comment id 26043): corrected final state — platform services running with autostart, only n8n stopped (`restart=no`), integrations 104 → 0, production untouched.
| 03.12.2026, 21:45 MSK | агент | plegkody (через канал) | Оператор перенаправил DNS .com на 89.169.133.0 (apex + portal/n8n/langfuse). Проверка: DNS обновлён (DoH Google/Cloudflare → 89.169.133.0; кэши с TTL 6-24 ч могут отдавать старый IP). Портал отдаёт 200 (изнутри и с внешнего хоста), Langfuse 200. **Сертификаты были просрочены** (portal — 01.12, langfuse — 30.11, n8n — 24.11): выполнено certbot renew -n --no-random-sleep-on-renew, все 5 сертификатов обновлены (portal до 03.03.2027), nginx перезагружен. Apex https://metapromt.com отдаёт 200, но с сертификатом langfuse (нет 443 default_server под apex) — при необходимости отдельный vhost/redirect. |
| 03.12.2026, 21:55 MSK | агент | локально (репо) | Диагностика локального доступа: DNS отдаёт 89.169.133.0, портал с внешних хостов 200, но на рабочей машине браузер не открывает portal.metapromt.com — трафик на 89.169.133.0 уходит в VPN happ-xray (tracert: цель на 1-м хопе), соединение нестабильно (curl 200/000 вперемешку); при curl --interface <Wi-Fi> — стабильно 200. Решение: bypass 89.169.133.0/*.metapromt.com в VPN. Добавлено в раздел «Доступ». |
