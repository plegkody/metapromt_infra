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
| Группа `docker` (= root) | да | **нет** |
| Чтение/запись кода — оба чекаута (`metapromt_platform`, `metapromt_platform_test`) | да | да |
| Чтение env-файлов/секретов (`.env`, `.env.test`, `.deploy.env`) | да | да |
| Подключение к Postgres (`psql`, `127.0.0.1:5455` prod / `5456` test) | да | да (клиент `psql` установлен) |
| Деплой: `git pull`, `pip install`, `npm ci/build`, `rsync` UI | да | да |
| Запись в UI-каталоги `/var/www/portal*.metapromt.ru` | да | да |
| Перезапуск сервисов приложения (`metapromt-api`, `metapromt-api-test`) | да | да (через whitelist) |
| `nginx reload` | да | да (через whitelist) |
| Просмотр логов: `journalctl`, `/var/log/nginx`, `docker logs` (read-only) | да | да |
| Управление пользователями, `sudoers` | **да** | **нет** |
| Firewall (UFW), systemd-юниты, пакеты | **да** | **нет** |
| Полный доступ к Docker (`run`/`exec`/`compose up`) | да | **нет** |

## 3. Что разработчики могут и чего не могут (кратко)

**Могут (техподдержка и разработка в обоих контурах):**
- подключаться по SSH под своим пользователем (только ключ, без пароля);
- читать и менять код в обоих чекаутах, делать `git pull`, собирать UI;
- видеть секреты в `.env`/`.env.test`/`.deploy.env` (нужно для доступа к БД и деплоя);
- подключаться к Postgres и выполнять запросы (в т.ч. обновление данных);
- деплоить и перезапускать сервисы приложения, перезагружать nginx;
- смотреть логи (journal, nginx) и read-only состояние Docker.

**Не могут:**
- получать полный root (`sudo -i`, произвольные команды под root);
- входить в группу `docker` (что дало бы root-эквивалент);
- создавать/удалять пользователей, менять `sudoers`;
- управлять firewall и системными юнитами/пакетами;
- запускать произвольные контейнеры (`docker run`/`exec`).

Обоснование: продакшн с данными клиентов; полный root и `docker` дают неограниченный
доступ (в т.ч. к секретам всех организаций и к хосту через монтирование ФС). Уровень
разработчика покрывает реальные рабочие сценарии без этих рисков.

## 4. Техническая реализация

- **Пользователи:** создаются `adduser --disabled-password` (вход только по ключу);
  публичные ключи скопированы с сервера `trendkey` (`/home/<user>/.ssh/authorized_keys`, 600).
- **Группы:** `metapromt-dev`; дополнительно `systemd-journal` (чтение journal) и `adm`
  (чтение `/var/log`).
- **Доступ к файлам:** через **аддитивные ACL** группы `metapromt-dev` (`rwX` рекурсивно
  + default на новые файлы) на `/srv/metapromt/repos` и `/var/www/portal*.metapromt.ru`.
  Владелец/группа файлов (в т.ч. `www-data`, от имени которого работает приложение) **не
  меняются**. На каталогах выставлен setgid, чтобы новые файлы наследовали группу.
- **Ограниченный sudo** (`/etc/sudoers.d/metapromt-dev`), группа `%metapromt-dev`,
  `NOPASSWD` только на:
  - `systemctl restart metapromt-api`;
  - `systemctl restart metapromt-api-test`;
  - `systemctl reload nginx`;
  - read-only docker: `ps`, `logs`, `inspect`, `stats`, `compose ps|logs`.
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
Ключи: Дарья — `gluush@gmail.com`, Игорь — `presentstan@codoproject.ru` (те же, что для
`trendkey`).

## 6. Управление политикой

- **Новых пользователей и любые изменения прав создаёт только главный администратор.**
- Изменения выполняются через `scripts/team_access_setup.sh` (или точечно) и фиксируются
  в журнале `servers/metapromt-smartape-1/server.md`.
- Парольный вход и вход под `root` пока оставлены включёнными (см. `docs/security.md` §2.8);
  после подтверждения ключевого доступа для всех — отдельным решением ужесточаем.
