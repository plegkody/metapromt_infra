# Политика доступа команды — smartape-1 (metapromt.ru, продакшн)

> Единый документ, описывающий **кто** и **что** может на продуктивном сервере
> MetaPromt (`metapromt-prod`, SmartApe VPS, метка `smartape-1`), и **как это
> технически устроено**. Утверждён как политика; изменения — только через
> главного администратора.
>
> Адреса сервера не хардкодятся: актуальные значения — в глобальном реестре
> `~/.config/opencode/servers.yaml` (ключ `metapromt-prod`), токены вида
> `{{metapromt-prod.ip}}` резолвятся там. Прикладные детали firewall/контуров —
> `docs/security.md`, `docs/contours_and_ports.md`.
>
> **27.11.2026:** доступы `dgutman` и `presentstan` отзывались на `metapromt-prod` и
> `metapromt-ruvds-de` (инцидент #1594). На `metapromt-prod` доступы восстановлены 28.11.2026
> по решению оператора (ключи, shell, `docker`, `adm`, `systemd-journal`, `metapromt-dev`);
> на `metapromt-ruvds-de` остаются отозванными. Политика пересматривается: цель — без root/docker/sudo.
>
> **13.12.2026:** расширен `NOPASSWD`-whitelist группы `metapromt-dev` для **полного деплоя**
> (`deploy_after_pull.sh`): рестарт `metapromt-api`/`-test`/`metapromt-worker`/`-test`,
> `systemctl is-active` / `systemctl status`, `journalctl -u` по сервисам, UI-выкладка в
> `/var/www/portal*.metapromt.ru` (`mkdir`/`rsync`/`find` точными командами) и `chown`.
> Полного `sudo` по-прежнему нет (`/bin/bash` запрещён).

## 1. Роли

| Роль | Человек | Unix-пользователь | Уровень |
|---|---|---|---|
| **Главный администратор** (технический директор) | Павел Легкодымов | `plegkody` (uid 1000) | Полный (root) |
| **Разработчик-архитектор** | Дарья Гутман | `dgutman` (uid 1003) | Ограниченный (developer) |
| **Разработчик-архитектор** | Игорь | `presentstan` (uid 1002) | Ограниченный (developer) |

Общая группа разработчиков: **`metapromt-dev`** (gid 1001). В неё входят
`dgutman`, `presentstan` и `plegkody`.

## 2. Матрица доступа

| Действие | Главный админ (`plegkody`) | Разработчик (`dgutman`/`presentstan`) |
|---|---|---|
| SSH-вход по ключу | да | да |
| Полный `sudo` (root) | **да** (`NOPASSWD: ALL`) | **нет** (только whitelist, см. §4) |
| Группа `docker` (= root) | да | **да** (с 14.10.2026 — см. §3) |
| Чтение/запись кода — оба чекаута (`metapromt_platform`, `metapromt_platform_test`) | да | да |
| Чтение и правка env-файлов контуров (`.env`, `.env.test`, `.deploy.env`, а также `/srv/metapromt/{prod,test}/{n8n,langfuse,postgres}/.env`) | да | да |
| Подключение к Postgres (`psql`, `127.0.0.1:5455` prod / `5456` test) | да | да (клиент `psql` установлен) |
| Деплой: `git pull`, `pip install`, `npm ci/build`, `rsync` UI | да | да |
| Запись в UI-каталоги `/var/www/portal*.metapromt.ru` | да | да |
| Перезапуск сервисов приложения (`metapromt-api`, `metapromt-api-test`) | да | да (через whitelist) |
| Рестарт воркера (`metapromt-worker`, `metapromt-worker-test`) | да | да (через whitelist, с 13.12.2026) |
| Полный деплой: UI-выкладка в `/var/www/portal*` (`mkdir`/`rsync`/`find`/`chown`), рестарт | да | да (через расширенный whitelist, с 13.12.2026) |
| Диагностика деплоя: `systemctl is-active` / `systemctl status`, `journalctl -u <svc>` | да | да (через whitelist, с 13.12.2026) |
| `nginx reload` | да | да (через whitelist) |
| Просмотр логов: `journalctl`, `/var/log/nginx`, `docker logs` (read-only) | да | да |
| Управление пользователями, `sudoers` | **да** | **нет** |
| Firewall (UFW), systemd-юниты, пакеты | **да** | **нет** |
| Полный доступ к Docker (`run`/`exec`/`compose up`) | да | **да** (с 14.10.2026) |

## 3. Что разработчики могут и чего не могут (кратко)

**Могут (техподдержка и разработка в обоих контурах):**
- подключаться по SSH под своим пользователем (только ключ, без пароля);
- читать и менять код в обоих чекаутах, делать `git pull`, собирать UI;
- видеть секреты в `.env`/`.env.test`/`.deploy.env` (нужно для доступа к БД и деплоя);
- подключаться к Postgres и выполнять запросы (в т.ч. обновление данных);
- деплоить и перезапускать сервисы приложения, перезагружать nginx;
- выполнять полный деплой `scripts/deploy_after_pull.sh` (с 13.12.2026): рестарт сервисов
  приложения и воркера, выкладка UI в каталоги портала — через ограниченный whitelist (`sudo`),
  не полный root;
- смотреть логи (journal, nginx);
- **управлять Docker напрямую** — через группу `docker`: `docker ps/logs/exec/run`,
  `docker compose up/down/restart` и т.п., **без `sudo`** (оба контура сразу — prod и test).

**Не могут:**
- получать полный root через `sudo` (`sudo -i`, произвольные команды под root);
- создавать/удалять пользователей, менять `sudoers`;
- управлять firewall и системными юнитами/пакетами.

Обоснование: продакшн с данными клиентов; уровень разработчика покрывает прикладные
сценарии (код, деплой, БД, логи) без полного `sudo`.

> **Изменение политики 14.10.2026.** По решению оператора разработчикам разрешён
> **полный доступ к Docker** (членство в группе `docker`) — чтобы они самостоятельно
> управляли контейнерами. Осознаваемые последствия: членство в группе `docker`
> **эквивалентно root на хосте** (любой участник может, например, смонтировать корень ФС
> внутрь контейнера), а контуры **prod и test находятся на одном сервере (один Docker
> daemon, один сокет `/var/run/docker.sock`)**, поэтому доступ получается **сразу к обоим
> контурам** и на уровне группы `docker` **технически не разграничивается**.

## 4. Техническая реализация

- **Пользователи:** создаются `adduser --disabled-password` (вход только по ключу);
  публичные ключи скопированы с сервера `trendkey` (`/home/<user>/.ssh/authorized_keys`, 600).
- **Группы:** `metapromt-dev`; дополнительно `systemd-journal` (чтение journal), `adm`
  (чтение `/var/log`) и **`docker`** (прямой доступ к Docker — с 14.10.2026, см. §3).
- **Доступ к файлам:** через **аддитивные ACL** группы `metapromt-dev` (`rwX` рекурсивно
  + default на новые файлы) на `/srv/metapromt/repos` и `/var/www/portal*.metapromt.ru`.
  Владелец/группа файлов (в т.ч. `www-data`, от имени которого работает приложение) **не
  меняются**. На каталогах выставлен setgid, чтобы новые файлы наследовали группу.
- **Runtime-env контуров (с 21.10.2026):** тот же ACL `rwX` (+ default) на
  `/srv/metapromt/{prod,test}/n8n` и `rw` на `.env` в `{prod,test}/{langfuse,postgres}`.
  Это даёт разработчику возможность самому менять переменные n8n/интеграций, не дожидаясь
  главного администратора. Осознаваемое следствие: в этих файлах лежат пароли БД, ключ
  шифрования n8n и секреты Langfuse — уровень доступа фактически равен «полный контур»
  (что согласуется с уже выданным членством в группе `docker`).
- **Ограниченный sudo** (`/etc/sudoers.d/metapromt-dev`), группа `%metapromt-dev`,
  `NOPASSWD` (без полного root) на:
  - `systemctl restart` сервисов `metapromt-api`, `metapromt-api-test`, `metapromt-worker`, `metapromt-worker-test`;
  - `systemctl is-active --quiet` и `systemctl status --no-pager` по этим же сервисам; `systemctl reload nginx`;
  - `journalctl -u <svc> -n 50 --no-pager` по этим сервисам (диагностика деплоя);
  - UI-выкладка: `mkdir -p`, `rsync`, `find` — **точными командами** для
    `/var/www/portal.metapromt.ru` и `/var/www/portal.test.metapromt.ru` (дефолтный
    `deploy_after_pull.sh`), и `chown` для этих каталогов;
  - read-only docker: `ps`, `logs`, `inspect`, `stats`, `compose ps|logs`.
  - Замечание: `chown` разрешён **без ограничения аргументов** — этот `sudoers` не принимает
    `:` в аргументах команды (`www-data:www-data`). Фактический уровень доступа не меняется:
    группа `docker` и так эквивалентна root.
- **Пакеты:** `acl`, `postgresql-client` (`psql`).
- **Провижининг:** идемпотентный скрипт `scripts/team_access_setup.sh`.
- **Проверка доступа:** проверять в **login-контексте** (`su - <user>`, либо реальный вход по
  ключу). `sudo -u <user>` может не подхватывать дополнительные группы, поэтому его результат
  (например «файл не читается») — не показатель.

## 5. Подключение (инструкция для разработчиков)

Развёрнутая обезличенная инструкция (настройка SSH под Windows и macOS, подключение, карта
сервисов) — `docs/developer_onboarding.md`.

`~/.ssh/config` на машине разработчика (адрес — из `servers.yaml`, ключ `metapromt-prod`):

```
Host smartape-1
    HostName <{{metapromt-prod.ip}}>
    User dgutman              # Павел: plegkody; Игорь: presentstan
    Port 22
    IdentityFile ~/.ssh/<ваш ключ>
    IdentitiesOnly yes
    ServerAliveInterval 60
```

Проверка: `ssh smartape-1 "whoami; hostname"` → должен вернуть вашего пользователя.
Ключи: Дарья — `gluush@gmail.com`, Игорь — `presentstan@gmail.com` (те же, что для
`trendkey`).

## 6. Управление политикой

- **Новых пользователей и любые изменения прав создаёт только главный администратор.**
- Изменения выполняются через `scripts/team_access_setup.sh` (или точечно) и фиксируются
  в журнале `servers/metapromt-smartape-1/server.md`.
- Парольный вход и вход под `root` пока оставлены включёнными (см. `docs/security.md` §2.8);
  после подтверждения ключевого доступа для всех — отдельным решением ужесточаем.
