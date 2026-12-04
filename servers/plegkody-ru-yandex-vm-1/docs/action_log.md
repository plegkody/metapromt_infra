# Журнал действий по серверу — plegkody-ru-yandex-vm-1 (`3keys-platform.com`)

> Хронологический **журнал действий**, выполнявшихся на сервере `plegkody-ru-yandex-vm-1`
> (реестровый ключ `plegkody-ru-yandex-vm-1`, псевдоним `3keys-platform`): дата/время (MSK), кто
> подключался, под каким пользователем, что именно делал, какие команды, что получилось и как
> откатить. Записывается **в том числе read-only проверки** (они тоже ценны для следующего агента).
>
> **Отличие от `server.md` §6.** `server.md` §6 — короткая сводка *изменений* (факт и суть). Этот
> файл — подробный *ход работы* (включая диагностику, промежуточные ошибки и откаты). Подробные
> технические выводы — в `server.md` §6 и в `docs/*`.
>
> **Правило ведения.** Каждое действие на сервере (изменение **и** read-only проверка) дописывается
> сюда отдельным блоком; ничего не удаляется и не переписывается.

## Шаблон записи

```
### <DD.MM.YYYY HH:MM MSK> - <краткое название>
- Кто / подключение: агент; пользователь на сервере.
- Тип: изменение | read-only | оператор.
- Причина: зачем делали.
- Команды: что выполнялось (кратко).
- Результат: что показали проверки.
- Откат: как вернуть.
- Ссылки: server.md §6, docs/*, задача #NNN.
```

## 03.12.2026 — создание ВМ и восстановление копии прежнего прода

### 03.12.2026 19:30 MSK - создание ВМ и restore Cloud Backup (оператор)
- Кто / подключение: **оператор**; консоль Yandex Cloud.
- Тип: оператор.
- Причина: поднять копию прежнего прода (бэкап 07.10.2026) для доступа к данным (задача #955).
- Команды/действия: создание ВМ `plegkody-ru-yandex-vm-1` (Ubuntu 22.04, 2 vCPU / 8 GiB / 160 GiB,
  ru-central1-a), `start recovery` из Cloud Backup.
- Результат: ВМ Running; восстановление в процессе.

### 03.12.2026 ~20:05 MSK - read-only: заведение сервера в реестре и структуре репо
- Кто / подключение: агент; локально (`C:\Users\plegk`).
- Тип: read-only (на сервере не выполнялось).
- Причина: зафиксировать новый сервер.
- Команды/действия: чтение `servers.yaml`, GLOSSARY, инфраструктурного репо; созданы
  `servers/plegkody-ru-yandex-vm-1/{server.md, env.example, docs/restore_and_activation.md}`; запись
  в `~/.config/opencode/servers.yaml` и `GLOSSARY.md`.
- Результат: SSH-доступ проверить не удалось.
- Ссылки: `server.md` §6; задача #955.

### 03.12.2026 ~20:30 MSK - read-only: проверка SSH (безуспешно)
- Кто / подключение: агент; локально; ключи `plegkody2`, `plegkody`.
- Тип: read-only.
- Команды: `ssh -i ~/.ssh/plegkody2 plegkody@89.169.133.0 "hostname; id; uptime"`.
- Результат: `kex_exchange_identification: Connection closed` — sshd не работает.

### 03.12.2026 20:45 MSK - клиентская настройка SSH-канала; статический IP
- Кто / подключение: агент; локально (оператор перевёл IP в статический).
- Тип: изменение (только на локальной машине: `~/.ssh/config`, `servers.yaml`, hosts).
- Причина: постоянный SSH-канал как у «прода» и «немецкого» сервера.
- Команды/действия: `channel.py ensure plegkody-ru-yandex-vm-1`; прямой `Host plegkody-vm-1`
  (ключ `~/.ssh/plegkody2`); `install-hosts`.
- Результат: канал создан, но `[DOWN]` (sshd на сервере не работал). Попутно устранено повреждение
  `~/.ssh/config` (2265 ведущих NUL-байт, бэкап сохранён).

### 03.12.2026 20:51 MSK - read-only: проверка после перезапуска ВМ (оператор перезапускал)
- Кто / подключение: агент; `ssh plegkody-ru-yandex-vm-1` (канал).
- Тип: read-only.
- Результат: вход работает (`plegkody`, `sudo -n` без пароля); канал `[UP]`, все форварды `[UP]`;
  `metapromt-api`, `metapromt-worker`, nginx активны, docker: n8n, Langfuse, `metapromt-age`;
  БД `metapromt` — 53 организации, `integrations_active=104/109`, 1.27 GB. Обнаружен факт:
  платформенная БД `metapromt-age` слушает `127.0.0.1:5455`, а не 5432 → форвард исправлен на
  `15432→5455` (+`15433→5432` для Langfuse PG).

### 03.12.2026 21:05 MSK - деактивация всех интеграций (БД)
- Кто / подключение: агент; `plegkody` (`sudo docker exec`).
- Тип: изменение (данные).
- Причина: указание оператора — отключить все интеграции во всех организациях на этом контуре.
- Команды: `UPDATE metapromt.integrations SET active=false, updated_at=now() WHERE active;`
- Результат: `before_active=104`, `UPDATE 104`, `after_active=0`; всего 109; орг 53; орг с активными
  интеграциями 0. Снимок «до»: `docs/data/integrations_active_before_2026-12-03.csv`.
- Откат: `UPDATE ... SET active=true ... WHERE id IN (<104 id из CSV>)` — см.
  `docs/integrations_deactivated_2026-12-03.md`.
- Замечание: боевой `metapromt-prod` не затрагивался.

### 03.12.2026 21:15 MSK - (ошибочно) остановка всех сервисов платформы
- Кто / подключение: агент; `plegkody` (`sudo`).
- Тип: изменение.
- Причина: неверно понятое указание «выключить все сервисы».
- Команды: `systemctl stop/disable` для `metapromt-worker`, `metapromt-api`, `nginx`, `php8.1-fpm`,
  `mariadb`; `docker stop` n8n + стек Langfuse, `restart=no`; `metapromt-age` оставлен.
- Результат: публично слушал только `:22`.

### 03.12.2026 21:28 MSK - исправление: работает всё, кроме n8n
- Кто / подключение: агент; `plegkody` (`sudo`).
- Тип: изменение (откат предыдущего шага).
- Причина: уточнение оператора — останавливать нужно **только n8n**.
- Команды: `systemctl enable/start` для `metapromt-worker`, `metapromt-api`, `nginx`, `php8.1-fpm`,
  `mariadb`; `docker update --restart=always` + `docker start` стек Langfuse;
  `docker update --restart=unless-stopped metapromt-age`; у `n8n` — `restart=no` и `stop`.
- Результат: все юниты `active+enabled`, Langfuse UP, `metapromt-age` UP; `n8n` Exited. Health:
  `http://127.0.0.1/` 200, `https://127.0.0.1/` 200, Langfuse `/api/public/health` 200.

### 03.12.2026 21:45 MSK - read-only: DNS `.com` + продление истёкших сертификатов
- Кто / подключение: агент; `plegkody` (`sudo`), внешняя проверка с `metapromt-prod`.
- Тип: read-only + изменение (сертификаты).
- Причина: оператор перенаправил DNS прежнего домена на ВМ; сайт не открывался из-за истёкших сертификатов.
- Команды: DoH-проверка; `certbot renew -n --no-random-sleep-on-renew`.
- Результат: домен указывает на `89.169.133.0`; сертификаты portal/langfuse/n8n/metapromt.com/
  rocketwork были просрочены → все 5 обновлены, nginx reload; portal — до 03.03.2027.
- Примечание: `certbot renew -n` по умолчанию спит до ~8 минут (random delay); при ручном запуске
  использовать `--no-random-sleep-on-renew`.

### 03.12.2026 21:55 MSK - read-only: почему не открывается из браузера локально
- Кто / подключение: агент; локальная машина.
- Тип: read-only.
- Команды: `nslookup`, `Resolve-DnsName`, DoH, `curl`, `Find-NetRoute`, `tracert`.
- Результат: DNS верный, сервер снаружи 200; трафик на `89.169.133.0` уходит в VPN `happ-xray`
  (цель на 1-м хопе), соединения нестабильны; `curl --interface <Wi-Fi IP>` — стабильно 200.
  Вывод: bypass `89.169.133.0` / `*.3keys-platform.com` в VPN.

## 04.12.2026 — переименование домена в `3keys-platform.com`

### 04.12.2026 07:15 MSK - переименование nginx-вхостов (и восстановление после ошибки)
- Кто / подключение: агент; `plegkody` (`sudo`).
- Тип: изменение.
- Причина: новый домен сервера `3keys-platform.com` (указание оператора).
- Команды: python-скрипт по `/etc/nginx/sites-available`: новое имя первым в `server_name`, старое
  `.com` вторым; regex WP-тенантов на оба зоны; переименование файлов и симлинков; `nginx -t`.
- Результат (важно): **первый прогон сломал конфиг** — скрипт принял строку-комментарий со словом
  `server_name` за директиву (`default:75`, `server_name directive is not allowed here`). Конфиги
  восстановлены из бэкапа `/root/3keys-rename-backup-20261204-071547` (при восстановлении была
  ошибка с пустой переменной пути — каталоги пересозданы, файлы скопированы из бэкапа), затем
  исправленный скрипт отработал: `nginx -t` OK, reload; старый и новый Host-заголовки — 200.
- Бэкап рабочего состояния: `/root/3keys-rename-backup-20261204-071608`.
- Сопутствующее (локально): `servers.yaml` (алиасы, `domain`, portal/langfuse/n8n, канал
  `3keys-platform`), GLOSSARY, `~/.ssh/config` (канал), `install-hosts`; карточка и docs обновлены.
- Откат: вернуть файлы из бэкапа + reload.

### 04.12.2026 07:27 MSK - выпуск сертификатов на новые имена
- Кто / подключение: агент; `plegkody` (`sudo`).
- Тип: изменение.
- Причина: DNS переключён, нужен валидный TLS на новые имена.
- Команды: `certbot certonly --nginx` для `portal`, `n8n`, `langfuse`,
  `rocketwork.test-blog` — каждый на **новое + старое** имя (переходный период).
- Результат: 4 сертификата выпущены (до ~04.03.2027); `ssl_certificate` в вхостах переключены на
  новые пути, `nginx -t` OK, reload. Бэкап конфигов: `/root/3keys-cert-swap-20261204-072719`.
- Проверка (с `metapromt-prod`): portal 200 `ssl=0`, langfuse 200 `ssl=0`, n8n 401 `ssl=0`.

### 04.12.2026 07:30 MSK - apex/www: сертификат и редирект на портал
- Кто / подключение: агент; `plegkody` (`sudo`).
- Тип: изменение.
- Причина: оператор добавил `A @` и `A www` на `89.169.133.0`.
- Команды: `certbot certonly --nginx -d 3keys-platform.com -d www.3keys-platform.com`; создан
  `/etc/nginx/sites-available/3keys-platform.com` (80 → https; 443 → 301 на
  `https://portal.3keys-platform.com`), симлинк в `sites-enabled`, `nginx -t`, reload.
- Результат: apex и www → 301 на портал, `ssl=0`; проверено с внешнего хоста.
- Откат: удалить симлинк/файл вхоста, вернуть сертификаты из бэкапа, reload.

- Ссылки на всё выше: `server.md` §6; `docs/restore_and_activation.md`;
  `docs/integrations_deactivated_2026-12-03.md`; задача **#955**.
