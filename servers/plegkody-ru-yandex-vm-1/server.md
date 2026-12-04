# Карточка сервера — plegkody-ru-yandex-vm-1 (Yandex Cloud, домен `3keys-platform.com`)

> Единый источник правды об этом сервере. **Перед любой операцией на сервере читай этот файл.**
> После любого изменения на сервере — дополняй секцию «Журнал изменений» (дата/время, кто сделал,
> под каким пользователем, что именно изменилось и что показали команды).
>
> Конкретные адреса — только в глобальном реестре `~/.config/opencode/servers.yaml` (ключ
> `plegkody-ru-yandex-vm-1`). Здесь адреса приведены для удобства чтения карточки.
>
> Подробный хронологический журнал всех действий (включая read-only проверки) — `docs/action_log.md`.

## 1. Общая информация

| Параметр | Значение |
|---|---|
| Алиас в репозитории | `plegkody-ru-yandex-vm-1` (registry key `plegkody-ru-yandex-vm-1`) |
| Имя VM у провайдера | `plegkody-ru-yandex-vm-1` (instance id `fhmkev6i4b15oaqk05ap`) |
| Описание в консоли | «Legkodymov.pro main VM» |
| Провайдер | Yandex Cloud (RU), зона `ru-central1-a` |
| Роль | **ВМ с восстановленной копией прежнего прода** (бэкап 07.10.2026), обслуживает платформу под доменом **`3keys-platform.com`**; не прод и не тест |
| Создана | 03.12.2026, 19:30 (по консоли Yandex) |
| Статус | Running; восстановление Cloud Backup прежнего прода от 07.10.2026 **завершено**, ВМ перезапущена — **весь восстановленный стек стартовал и работает** (`metapromt-api`, `metapromt-worker`, nginx, docker: n8n, Langfuse, `metapromt-age`). SSH-канал поднят, доступ проверен |
| Конфигурация | Intel Ice Lake, 2 vCPU (гарантированная доля 100%), 8 GiB RAM, диск 160 GiB |
| ОС | Ubuntu 22.04 LTS (Marketplace-образ «Ubuntu 22.04 LTS OS Login»); доступ по OS Login **выключен** |
| Стоимость | 5 579,65 ₽ (тариф «Free») |
| Сервисный аккаунт | `main` |
| Доступ к серийной консоли | разрешён |
| Политика обслуживания | по умолчанию |

**Паритет с прежним продом.** По ресурсам и ОС ВМ полностью повторяет погибший прежний прод
(реестровый ключ `metapromt-old-prod`, карточка `servers/metapromt-vm-ru-1/`): 2 vCPU / 8 GiB /
160 GiB / Ubuntu 22.04. Это позволяет держать на ней тот же стек, что был на прежнем проде.

## 2. Доступ

| Способ | Реквизиты |
|---|---|
| SSH через канал (основной) | `ssh 3keys-platform "..."` (алиас канала) или `ssh plegkody-ru-yandex-vm-1 "..."` — постоянный SSH-канал (`ssh-channel`, loopback `127.0.0.6:22022`); поднимается `python C:\Users\plegk\.config\opencode\skill\ssh-channel\channel.py ensure plegkody-ru-yandex-vm-1` |
| Прямой вход | `ssh plegkody-vm-1` → пользователь `plegkody`, порт 22, ключ `~/.ssh/plegkody2` (**тот же ключ, что был у прежнего прода**). Эквивалент: `ssh -i ~/.ssh/plegkody2 plegkody@89.169.133.0` |
| SSH-алиасы в `~/.ssh/config` | `3keys-platform`, `plegkody-ru-yandex-vm-1`, `plegkody.ru-yandex-vm-1`, `yandex-vm-1` — имена канала (управляются `channel.py ensure`); `plegkody-vm-1` — прямой адрес `89.169.133.0` |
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
> `:443` **нестабильно/зависает** — браузер не открывает `https://portal.3keys-platform.com`, хотя DNS
> отдаёт правильный IP. С внешних хостов портал стабильно отвечает 200. Решение: добавить
> `89.169.133.0` / `*.3keys-platform.com` в DIRECT (bypass) правила VPN либо временно отключить VPN;
> после — `ipconfig /flushdns`. Проверка: `curl.exe -s -o NUL -w "%{http_code}" https://portal.3keys-platform.com/` → `200`.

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

- ВМ создана, чтобы **поднять резервную копию прежнего прода (Cloud Backup от 07.10.2026)** и извлечь
  из неё нужные данные (БД, файлы) для миграции на текущий прод `metapromt.ru`. Теперь эта ВМ
  обслуживается под доменом **`3keys-platform.com`**.
- Связанная задача: **#955** «Миграция исторических данных со старого прода на новый `metapromt.ru`».
- Безопасная последовательность обращения с поднятым контуром (чтобы он не начал работать «вторым
  продом» и не создал дубли/эхо) описана в SOP:
  `servers/metapromt-vm-ru-1/docs/old_server_activation_scenario.md`
  (ветка `docs/old-server-activation-scenario`).
- Подробности текущего восстановления и дальнейших шагов — `docs/restore_and_activation.md`.

### Домены

- **`3keys-platform.com`** — домен этого сервера. DNS переключён (04.12.2026): `A @`, `A *`,
  `A www` → `89.169.133.0`; проверено через DoH Google/Cloudflare (apex, www, portal, n8n, langfuse,
  `rocketwork.test-blog` — все `89.169.133.0`). nginx-вхосты переименованы
  (`portal/n8n/langfuse.3keys-platform.com`, `rocketwork.test-blog.3keys-platform.com`), в `server_name`
  новые имена **первыми**, старые `.com` — вторыми на время переходного периода.
- **Сертификаты выпущены** (04.12.2026, `certbot certonly --nginx`): `portal`, `n8n`, `langfuse`,
  `rocketwork.test-blog` — каждый на новое + старое имя (оба работают без предупреждений); плюс
  `3keys-platform.com` (apex + www), действительны до ~04.03.2027. SSL-проверка с внешнего хоста:
  `portal → 200 ssl=0`, `langfuse → 200 ssl=0`, `n8n → 401 ssl=0`.
- **Apex/www:** вхост `/etc/nginx/sites-available/3keys-platform.com` — `80 → 301 https`, `443 → 301`
  на `https://portal.3keys-platform.com`. Проверено: apex и www отдают 301 с валидным сертификатом.
- Прежний домен `.com` пока ещё указывает на эту ВМ (`89.169.133.0`) и обслуживается nginx как
  вторичное имя; когда он станет не нужен — убрать его из `server_name` и из renewal-конфигов.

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
- Публично слушают `22`, `80`, `443`, `3000` (Langfuse), `9090` (MinIO); `ufw` выключен.
- Cron `backup-n8n.sh` (pg_dump БД `n8n`, 03:20) оставлен — сервисы не запускает, только дампит
  БД `n8n` через `metapromt-age`.
- **Домены:** `3keys-platform.com` (apex/www) и `portal/n8n/langfuse.3keys-platform.com` указывают на
  `89.169.133.0`; сертификаты выпущены (до ~04.03.2027), apex редиректит на портал. Прежний домен пока
  указывает сюда же и обслуживается как вторичное имя (сертификаты покрывают оба набора имён).
- **Публичная экспозиция:** восстановленный портал со старыми данными доступен из интернета по IP и
  по прежнему домену (интеграции отключены, n8n остановлен).
- OS Login выключен: учёт SSH-ключей — вручную (метаданные `ssh-keys` / `authorized_keys`).

## 6. Журнал изменений

| Дата/время (MSK) | Кто | Пользователь | Что изменилось |
|---|---|---|---|
| 03.12.2026 | агент | локально (репо) | Заведён сервер в реестре (`servers.yaml`, ключ `plegkody-ru-yandex-vm-1`) и в структуре репозитория: созданы `servers/plegkody-ru-yandex-vm-1/server.md`, `env.example`, `docs/restore_and_activation.md`. Зафиксированы параметры из консоли Yandex Cloud. |
| 03.12.2026, ~20:30 | агент | локально (репо) | Оператор перевёл публичный IP в статический (`89.169.133.0`) и подтвердил тот же SSH-ключ, что у прежнего прода (`plegkody2`). Добавлены `ssh_alias: plegkody-vm-1` (Host-блок в `~/.ssh/config`) и блок `channel:` (loopback `127.0.0.6:22022`). Заодно устранено повреждение `~/.ssh/config` (2265 ведущих NUL-байт). |
| 03.12.2026, 20:51 MSK | агент | plegkody (через канал) | Оператор перезапустил ВМ — сервисы поднялись. Проверен вход `ssh plegkody-vm-1` и канал `ssh plegkody-ru-yandex-vm-1`: `[UP]` SSH + все форварды. Форвард БД исправлен: платформенная БД `metapromt-age` слушает `127.0.0.1:5455`, поэтому `15432→5455` (добавлен `15433→5432` — Langfuse PG). Инвентаризация: `metapromt-api`/`metapromt-worker`/nginx активны, docker: n8n, Langfuse, metapromt-age; БД `metapromt` — 53 организации, `integrations_active=104/109`, размер 1.27 GB; публично слушают 80/443/3000/9090, `ufw` выключен. **Контур «живой» — требуется остановка n8n/worker/api по SOP.** |
| 03.12.2026, 21:05 MSK | агент | plegkody (через канал) | По указанию оператора деактивированы **все интеграции всех 53 организаций** (главных и подчинённых) на восстановленном контуре: `UPDATE metapromt.integrations SET active=false, updated_at=now() WHERE active` — было 104 активных, стало 0. Снимок до изменения: `docs/data/integrations_active_before_2026-12-03.csv`; порядок и откат — `docs/integrations_deactivated_2026-12-03.md`. Боевой `metapromt-prod` не затрагивался. `metapromt-worker`/n8n пока работают — остановка по SOP Шаг 1 ещё не выполнялась. |
| 03.12.2026, 21:15 MSK | агент | plegkody (через канал) | По указанию оператора остановлены и сняты с автозапуска все сервисы приложения: `metapromt-worker`, `metapromt-api`, `nginx`, `php8.1-fpm`, `mariadb` (stop + disable); docker `n8n` и стек Langfuse остановлены, `restart=no`. Остался работать только `metapromt-age` (Postgres, порт 5455) для выгрузки — ему тоже снят автозапуск (`restart=no`). Публично слушает только 22. Cron `backup-n8n.sh` оставлен (pg_dump, сервисы не запускает). |
| 03.12.2026, 21:28 MSK | агент | plegkody (через канал) | **Уточнение оператора:** останавливать и снимать с автозапуска нужно только n8n; остальные сервисы платформы должны работать с автозапуском. Исправлено: `metapromt-worker`, `metapromt-api`, `nginx`, `php8.1-fpm`, `mariadb` — снова active + enabled; стек Langfuse запущен, `restart=always`; `metapromt-age` — запущен, `restart=unless-stopped`. Остановлен только `n8n` (`restart=no`). Интеграции остаются деактивированными (104 → 0). Публично: 22/80/443/3000/9090. |
| 04.12.2026, 07:20 MSK | агент | plegkody (через канал) | **Переименование домена в `3keys-platform.com`** по указанию оператора. Nginx: вхосты переименованы (`portal/n8n/langfuse.3keys-platform.com`, `rocketwork.test-blog.3keys-platform.com`), в `server_name` новое имя первым, старое `.com` — вторым (переходный период), regex WordPress-тенантов принимает оба зоны; `nginx -t` OK, reload выполнен, старый и новый Host-заголовки отвечают 200. Бэкап конфигов: `/root/3keys-rename-backup-20261204-071608` (sites-available/enabled + letsencrypt/renewal). SSH: добавлен алиас `3keys-platform` (канал, `127.0.0.6:22022`), hosts-файл обновлён. Реестр: `aliases` + `portal/langfuse/n8n` + `domain`; у `metapromt-old-prod` убран домен-алиас (домен больше не принадлежит той ВМ). **DNS `3keys-platform.com` ещё не переключён** (apex → 95.163.244.138, поддомены NXDOMAIN); сертификаты на новые имена ждут DNS. |
| 03.12.2026, 21:45 MSK | агент | plegkody (через канал) | Оператор перенаправил DNS прежнего домена на 89.169.133.0 (apex + portal/n8n/langfuse). Проверка: DNS обновлён (DoH Google/Cloudflare → 89.169.133.0; кэши с TTL 6-24 ч могут отдавать старый IP). Портал отдаёт 200 (изнутри и с внешнего хоста), Langfuse 200. **Сертификаты были просрочены** (portal — 01.12, langfuse — 30.11, n8n — 24.11): выполнено certbot renew -n --no-random-sleep-on-renew, все 5 сертификатов обновлены (portal до 03.03.2027), nginx перезагружен. Apex по прежнему домену отдаёт 200, но с сертификатом langfuse (нет 443 default_server для apex) — при необходимости отдельный vhost/redirect. |
| 03.12.2026, 21:55 MSK | агент | локально (репо) | Диагностика локального доступа: DNS отдаёт 89.169.133.0, портал с внешних хостов 200, но на рабочей машине браузер не открывает портал по прежнему домену — трафик на 89.169.133.0 уходит в VPN happ-xray (tracert: цель на 1-м хопе), соединение нестабильно (curl 200/000 вперемешку); при curl --interface <Wi-Fi> — стабильно 200. Решение: bypass 89.169.133.0 / *.прежний-домен в VPN. Добавлено в раздел «Доступ». |
| 04.12.2026, 07:30 MSK | агент | plegkody (через канал) | Оператор переключил DNS 3keys-platform.com: A @, A *, A www → 89.169.133.0. Проверка DoH (Cloudflare/Google): apex, www, portal, n8n, langfuse, ocketwork.test-blog — все на 89.169.133.0. Выпущены сертификаты certbot certonly --nginx для portal/n8n/langfuse/rocketwork (каждый на новое + старое имя) и для apex+www; ssl_certificate переключены на новые сертификаты, 
ginx -t OK, reload. Добавлен вхост /etc/nginx/sites-available/3keys-platform.com (apex/www → 301 на https://portal.3keys-platform.com). Внешняя проверка: portal 200 ssl=0, langfuse 200 ssl=0, n8n 401 ssl=0, apex/www 301 ssl=0. |
