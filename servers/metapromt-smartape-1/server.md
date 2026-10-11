# Карточка сервера — smartape-1 (metapromt.ru)

> Единый источник правды об этом сервере. **Перед любой операцией на сервере читай этот файл.**
> После любого изменения на сервере — дополняй секцию «Журнал изменений» (дата/время, кто сделал,
> под каким пользователем, что именно изменилось и что показали команды).
>
> Реквизиты доступа: `secrets/metapromt-smartape-1.env` (git-ignored); подключение — `ssh smartape-1 "..."`
> (ключ `plegkody2`) или `python tools/ssh.py smartape-1 "..."` (пароль из env).
>
> Передача контекста для продолжения работ в другой сессии — `servers/metapromt-smartape-1/HANDOFF.md`.

## 1. Общая информация

| Параметр | Значение |
|---|---|
| Алиас в репозитории | `metapromt-smartape-1` (registry key `metapromt-prod`, aliases `prod`, `smartape-1`, `metapromt.smartape`) |
| Название / hostname | metapromt.ru |
| Роль | **новый продуктивный** сервер MetaPromt (прежний прод metapromt.com → тестовый, сейчас недоступен) |
| Имя VM у провайдера | metapromt-smartape-1 (VM id 95173) |
| Провайдер | SmartApe (https://vps.smartape.net) |
| IP-адрес | 91.219.151.244 (основной); 94.198.52.193 (доп.) |
| ОС | Ubuntu 26.04 LTS; kernel 7.0.0-22-generic (x86_64) |
| Конфигурация | 12 vCPU (Intel Xeon Gold) / 62 GiB RAM / 500 GB NVMe (KVM), swap 0 |
| Диск | файловая система `/` — 493 GB всего, занято ~2.9 GB |
| Тариф | Конфигуратор NVMe VPS (Intel Xeon Gold) — оплачен до 2027-01-09 |
| Панель управления | VMmanager — https://vps.smartape.net |
| Виртуальный диск | vm1833791 (Storage1 (DIR)) |
| Сетевой интерфейс | ens3, MAC 52:54:00:12:6A:68 |

## 2. Доступ

| Способ | Реквизиты |
|---|---|
| Ключевой вход (основной) | `ssh smartape-1` → пользователь `plegkody` (ключ `~/.ssh/plegkody2` из `~/.ssh/config`). Алиас `smartape-1`: HostName 91.219.151.244, User plegkody, IdentityFile ~/.ssh/plegkody2, ForwardAgent yes |
| Ключевой вход для root | тот же ключ в `/root/.ssh/authorized_keys` — `ssh root@91.219.151.244` |
| Пароль по SSH (root) | пароль в `secrets/metapromt-smartape-1.env` (`SSH_PASSWORD`) — подключаться только через `python tools/ssh.py smartape-1 ...`; **включён** (отключить только по явному указанию после проверки ключевого доступа) |
| Пользователи | `plegkody` (uid 1000, в группе `sudo`, NOPASSWD), `root` |
| Панель VMmanager | `VM_URL` / `VM_LOGIN` / `VM_PASSWORD` в `secrets/metapromt-smartape-1.env` |

## 3. Сеть

| Интерфейс | IP-адрес | Маска | Шлюз |
|---|---|---|---|
| ens3 | 91.219.151.244 (основной) | 255.255.255.0 | 91.219.151.254 |
| ens3 | 94.198.52.193 (доп.) | 255.255.255.128 | 94.198.52.254 |

DNS (план) — записи `A` → `91.219.151.244`:
- prod: `portal.metapromt.ru`, `langfuse.metapromt.ru`, `n8n.metapromt.ru`
- test: `portal.test.metapromt.ru`, `langfuse.test.metapromt.ru`, `n8n.test.metapromt.ru`

**apex `metapromt.ru` пока НЕ трогаем** — там сейчас сайт (CS-Cart) на другом хостинге (отдельная будущая миграция).
WordPress `*.test-blog.metapromt.com` остаётся на `.com`. TTL 300 на время миграции.

## 4. Программное обеспечение

Инвентаризация (10.10.2026): чистый сервер Ubuntu 26.04 LTS.

- Слушает только `sshd :22` (IPv4+IPv6) — больше публичных портов нет.
- nginx, Docker, СУБД, PHP и т.п. — **не установлены** (стек ещё не развёрнут).
- Развёртывание — по runbook: `servers/metapromt-smartape-1/docs/full_bootstrap_runbook.md`
  (адаптирован из `metapromt.com`).
- План контуров и портов (prod + test, изоляция портов): `servers/metapromt-smartape-1/docs/contours_and_ports.md`.

## 5. Ограничения / риски

- Новый рабочий сервер — после настройки доступ на запись должен быть ограничен.
- Парольный SSH пока включён (осознанно, до завершения настройки ключевого доступа).
- Публичные проверки nginx/certbot невозможны до появления DNS-записей `metapromt.ru`.
- Дополнительный IP (94.198.52.193) присутствует, назначение не подтверждено.

## 6. Журнал изменений

| Дата/время (MSK) | Кто | Пользователь | Что изменилось |
|---|---|---|---|
| 10.10.2026 ~14:30 | агент | локально (репо) | Заведён сервер `smartape-1` в структуре репозитория: созданы `servers/metapromt-smartape-1/server.md` и `servers/metapromt-smartape-1/env.example`; при отсутствии реального пароля файл `secrets/metapromt-smartape-1.env` создан из шаблона. |
| 10.10.2026 ~15:10 | агент | root (пароль) | Настроен ключевой SSH-доступ: публичный ключ `plegkody2` добавлен в `/root/.ssh/authorized_keys`; создан пользователь `plegkody` (ключ в `/home/plegkody/.ssh/authorized_keys`, группа `sudo`, `/etc/sudoers.d/plegkody` NOPASSWD); парольная аутентификация оставлена включённой. Проверено: `ssh smartape-1` → `plegkody`, `sudo -n` работает; `ssh root@91.219.151.244` → `root`. |
| 10.10.2026 ~15:15 | агент | plegkody | Инвентаризация: Ubuntu 26.04 LTS (kernel 7.0.0-22-generic), 12 vCPU / 62 GiB RAM / 500 GB (`/` занято 2.9 GB), swap нет; слушает только `sshd :22`. Приложения не установлены. |
| 10.10.2026 ~15:20 | агент | локально (репо) | Создан глобальный навык `metapromt-smartape-1` (`~/.cursor/skills/metapromt-smartape-1/SKILL.md`). В проект перенесён и адаптирован runbook → `servers/metapromt-smartape-1/docs/full_bootstrap_runbook.md`. Заведены локальные задачи (platform-tasks): bootstrap metapromt.ru, SSH-доступ, перенос runbook, DNS-записи. |
| 10.10.2026 ~15:40 | агент | локально (репо) | Уточнение требований оператора: поднимаем **два контура** (prod и test) с порталом, Langfuse и n8n в каждом, с изоляцией портов. Добавлен план `servers/metapromt-smartape-1/docs/contours_and_ports.md`. DNS-план расширен (prod + test + n8n); apex `metapromt.ru` не трогаем (там сайт CS-Cart на другом хостинге). Обновлены локальные задачи (родитель, DNS, новая подзадача n8n/test-контур). |
| 10.10.2026 ~16:00 | оператор | панель reg.ru | Оператор завёл DNS-записи (зона `metapromt.ru` на `ns1.reg.ru`/`ns2.reg.ru`). Прод-записи и `portal.test` работают: `portal.metapromt.ru`, `langfuse.metapromt.ru`, `n8n.metapromt.ru`, `portal.test.metapromt.ru` → 91.219.151.244 ✓. При этом `langfuse.test.metapromt.ru` и `n8n.test.metapromt.ru` отдают **NXDOMAIN на авторитативных NS**, хотя в панели отображаются — им требуется повторно сохраниться/примениться. Apex `@` и `www` по-прежнему → 185.179.190.68 (сайт CS-Cart, не трогаем). |
| 10.10.2026 ~16:20 | оператор | панель reg.ru | Оператор удалил и заново добавил `A langfuse.test` и `A n8n.test`. Перепроверка: **все 6 записей** резолвятся → 91.219.151.244 (авторитативные NS `ns1.reg.ru`/`ns2.reg.ru` и публичные 1.1.1.1/8.8.8.8/9.9.9.9): portal, langfuse, n8n, portal.test, langfuse.test, n8n.test. DNS-этап закрыт. |
| 10.10.2026 ~17:00 | агент | plegkody (sudo) | Runbook §1: `apt update && upgrade` (46 пакетов; установлен kernel 7.0.0-38, работающий — 7.0.0-22) + базовые пакеты. Версии: git 2.53.0, curl 8.18.0, openssl 3.5.5, rsync 3.4.1, unzip 6.00. ОС: Ubuntu 26.04 LTS (codename `resolute`). |
| 10.10.2026 ~17:05 | агент | plegkody (sudo) | Runbook §2: установлены `nginx` 1.28.3 (Ubuntu) + `certbot` 4.0.0 + `python3-certbot-nginx`; `nginx.service` enabled+active, `nginx -t` ok. Сертификаты — позже. |
| 10.10.2026 ~17:10 | агент | plegkody (sudo) | Runbook §4: Docker Engine 29.9.0 + Compose plugin v5.6.0 + buildx 0.38.0 из официального репо Docker (dist `resolute`); `docker.service` enabled+active; `plegkody` добавлен в группу `docker` (нужна новая сессия; сейчас через `sudo docker`). |
| 10.10.2026 ~17:25 | агент | plegkody (sudo) | Runbook §5 (prod): развёрнут PostgreSQL + Apache AGE: `/srv/metapromt/prod/postgres` (проект `mp-prod`, контейнер `metapromt-age-prod`, сеть `mp-prod-net`, `127.0.0.1:5455`). Образ — кастомная сборка `metapromt/age-pgvector:local` (apache/age PG 18.6 + `postgresql-18-pgvector` 0.8.7). Расширения `age` 1.8.0 и `vector` 0.8.7 включены; `ALTER DATABASE metapromt` → `session_preload_libraries='age'`, `search_path=metapromt,ag_catalog,"$user",public`. `POSTGRES_PASSWORD` сгенерирован на сервере, `.env` 600. Хост: `vm.overcommit_memory=1` (Redis). Слушают только `:80`, `:22`, `127.0.0.1:5455`. |
| 10.10.2026 ~17:45 | агент | plegkody (sudo) | Runbook §6 (prod): Langfuse v3 self-hosted в `/srv/metapromt/prod/langfuse` (проект `mp-prod-langfuse`). Порты только `127.0.0.1`: web 3000, worker 3030, clickhouse 8123/9000, minio 9010(S3)/9020(console), postgres 5432, redis 6379. Секреты сгенерированы на сервере (`.env` 600); S3==MINIO пароль (`EVENT_SECRET_MATCH=yes`), bucket `langfuse` авто-создан. Org/project/user+ключи через `LANGFUSE_INIT_*` (MetaPromt, admin@metapromt.ru). Нюанс: `cgr.dev/chainguard/minio` → 403, `minio/minio` удалён с Docker Hub → используется `bitnamilegacy/minio:latest`. Все контейнеры healthy. |
| 10.10.2026 ~17:50 | агент | plegkody (sudo) | Nginx vhost `langfuse.metapromt.ru` → `127.0.0.1:3000`; TLS Let's Encrypt (ECDSA) выпущен и установлен с редиректом http→https 301. Внешняя проверка: `https://langfuse.metapromt.ru/api/public/health` → 200. |
| 10.10.2026 ~18:15 | агент | plegkody (sudo) | Runbook §7 (prod): репозиторий склонирован в `/srv/metapromt/repos/metapromt_platform` (коммит `19b2756e`, ветка main). Актуальный remote — `git@github.com:plegkody/platform.git` (НЕ `metapromt_platform`). |
| 10.10.2026 ~18:30 | агент | plegkody (sudo) | Runbook §8 (prod): Python venv (3.14.4) + deps (`pip install -r be/requirements.txt`; доп. `psycopg[binary]` 3.3.6 для Alembic/SQLAlchemy 2.1). `be/.env` сгенерирован (600/640), `POSTGRES_CONNECTION_STRING`→`127.0.0.1:5455/metapromt`, storage/crawl4ai/playwright пути, Langfuse-ключи, org MetaPromt, супер-админ `superadmin@metapromt.ru`. Схема: drop+`init_dev_schema`+startup-bootstrap; граф `metapromt_graph`. systemd `metapromt-api` (www-data, `127.0.0.1:8000`) active; health ok. UI: Node 22, сборка → `/var/www/portal.metapromt.ru`. Автодеплой: `core.hooksPath=.githooks`; симлинк `/var/www/portal.metapromt.com`→`.ru`. Playwright chromium установлен. |
| 10.10.2026 ~18:40 | агент | plegkody (sudo) | Nginx vhost `portal.metapromt.ru` (UI static + `/api/`→127.0.0.1:8000, SSE buffering off); TLS Let's Encrypt (ECDSA) + redirect 301. Внешне: `https://portal.metapromt.ru/` → 200 (SPA), `/api/*` проксируется. |
| 10.10.2026 ~19:00 | агент | plegkody (sudo) | n8n (prod, вне runbook): `/srv/metapromt/prod/n8n` (проект `mp-prod-n8n`, контейнер `n8n-prod`, сеть `mp-prod-net`, `127.0.0.1:5678`). БД `n8n` + роль `n8n_app` в prod-Postgres (`metapromt-age-prod`). Секреты (`N8N_ENCRYPTION_KEY`, БД, basic-auth) в `.env` 600. Nginx vhost `n8n.metapromt.ru` (editor basic-auth, `/webhook/`,`/webhook-test/` открыты, websocket), TLS Let's Encrypt + 301. Проверки: editor → 401, webhook → 404, http → 301, `healthz` → 200, хранилище Postgres (SQLite нет). |
| 10.10.2026 ~19:05 | агент | локально (репо) | Runbook §9–§10 (prod) пройдены: сервисы active, докер-контейнеры healthy, публично только `:22/:80/:443`, TLS renew dry-run ок, portal/langfuse 200, login smoke 200. |
| 10.10.2026 ~19:20 | агент | plegkody (sudo) | **Тестовый контур** развёрнут (по `contours_and_ports.md`): Postgres+AGE `metapromt-age-test` (`mp-test`, `127.0.0.1:5456`, схема `metapromt_test`, age+vector); Langfuse v3 `mp-test-langfuse` (web 3001, worker 3031, ch 8124/9001, minio 9011/9021, pg 5433, redis 6380; org «MetaPromt Test»); backend `metapromt-api-test` (systemd, `be/.env.test`, `127.0.0.1:8001`, schema metapromt_test); UI в `/var/www/portal.test.metapromt.ru`; n8n `n8n-test` (`127.0.0.1:5679`, БД `n8n_test`). Nginx vhosts portal.test/langfuse.test/n8n.test + один LE-сертификат (3 SAN) с 301. Проверки: portal.test→200, langfuse.test health→200, n8n.test editor→401, webhook→404; login smoke→200. |
| 10.10.2026 ~19:40 | агент | локально (platform-репо) | Правки в platform-репозитории (2 локальных коммита): `be/requirements.txt` += `psycopg[binary]` (SQLAlchemy 2.1 маппит `postgresql://` на драйвер psycopg v3 — нужен для Alembic); `scripts/deploy_after_pull.sh` сделан **универсальным** (без домена; сервер-специфика из git-ignored `<repo>/.deploy.env`: `UI_DEPLOY_DIRS`, `BACKEND_SERVICES`, `BACKEND_HEALTHCHECK_URLS`); `/.deploy.env` добавлен в `.gitignore`; обновлён `docs/dev/deploy_selective_restart.md`. Коммиты `6e2efd26`, `16be7b00` — **не запушены** (локальная ветка на 73 коммита впереди origin/main). |
| 10.10.2026 ~19:45 | агент | plegkody (sudo) | Сервер: удалён неверный симлинк `/var/www/portal.metapromt.com`; создан `<repo>/.deploy.env` (UI→`/var/www/portal.metapromt.ru` + `/var/www/portal.test.metapromt.ru`; сервисы `metapromt-api metapromt-api-test`; health 8000/8001); в checkout установлен новый универсальный `scripts/deploy_after_pull.sh`. |
| 10.10.2026 ~19:50 | агент | plegkody (sudo) | Добавлен механизм безопасной подстановки секретов (для LiteLLM и любых env): `/usr/local/bin/apply_env_patch` (+ исходник `apply_env_patch.sh` в навыке `metapromt-smartape-1`), каталог `/srv/metapromt/env_patches/` (700), файл `pending.env` (`LITELLM_VIRTUAL_KEY=CHANGE_ME`) — оператор вписывает значения, агент применяет только эти ключи. Workflow добавлен в навыки прод-серверов. |
| 10.10.2026 ~20:00 | агент | plegkody (sudo) | По фидбэку оператора: откачена прямая правка tracked-файла `scripts/deploy_after_pull.sh` в серверном checkout (`git checkout --`), tracked-файлы чисты; универсальный скрипт доедет штатно через коммит→push→pull. |
| 10.10.2026 ~20:05 | агент | plegkody (sudo) | Удалён `LITELLM_METAPROMT_SEPTOLIT_VIRTUAL_KEY` из `be/.env` и `be/.env.test` (виртуальные ключи организаций задаются в UI и хранятся в БД; в env остаётся только дефолтный `LITELLM_VIRTUAL_KEY`). Backend'ы перезапущены, health ok. Комментарий из `env_patches/pending.env` убран. |
| 10.10.2026 ~20:10 | агент | локально (репо/правила) | В глобальный `AGENTS.md` добавлено правило: tracked-файлы на сервере менять только через коммиты (прямые правки — лишь по явному файл-скоупному указанию). В platform-репо: `be/.env.test` добавлен в `.gitignore`, septolit-ключ убран из `.env.prod.example` (коммит `24bd4867`). |
| 10.10.2026 ~20:20 | агент | plegkody (sudo) | Env-инструменты расширены: единый `/usr/local/bin/env_file_tool` (`keys` — только имена; `patch` — точечно; `replace` — замена файла целиком; бэкапы `<target>.bak.<ts>`, значения не выводятся). Старый `apply_env_patch` удалён. В навык `metapromt-smartape-1` добавлены клиентские обёртки `env-fetch.ps1` / `env-push.ps1` / `env-keys.ps1` (pull env целиком → правка локально → push). Инвариант: агент видит только ИМЕНА переменных, никогда значения. Проверено на dummy-файлах. |
| 10.10.2026 ~20:35 | агент | plegkody (sudo) | Env-workflow доработан: `env-push.ps1` нормализует CRLF→LF при заливке и по умолчанию УДАЛЯЕТ локальный файл (`-KeepLocal` — сохранить); `env_file_tool patch` игнорирует `\r` в значениях. В навык `metapromt-smartape-1` и в глобальный `AGENTS.md` добавлены правила (env-файлы только в git-ignored местах; LF при записи на Unix-сервер; удаление локальной копии после push). Прод `be/.env` залит обратно целиком (replace), `metapromt-api` перезапущен, health ok. Тестовый `be/.env.test` скачан на локальную машину `secrets/metapromt-smartape-1.test.be.env` для просмотра. |
| 10.10.2026 ~21:30 | агент | локально (репо) | Реструктуризация инфраструктуры: папка сервера `servers/smartape-1` → `servers/metapromt-smartape-1` (обновлены ссылки, `git mv`); `secrets/smartape-1.env` → `secrets/metapromt-smartape-1.env`. Registry key переименован `prod` → `metapromt-prod` (aliases: `prod`, `smartape-1`, `metapromt.smartape`); навык `metapromt-smartape-1` перенесён из глобального корня в `servers/metapromt-smartape-1/skills/` (в глобальном — stub). Обновлены `{{metapromt-prod.*}}`-токены и глобальные GLOSSARY/AGENTS. На сам сервер изменений не вносилось. |
| 10.10.2026 ~20:20 | агент | локально (репо) + `ssh smartape-1` | Расследование инцидента «нестабильное SSH» (`docs/ssh_connectivity_incident_2026-10-10.md`): сбои **не воспроизводятся** (SSH 25/25 успешных, ICMP 4/4, оба IP :22 открыты). На сервере **нет** `ufw`, `fail2ban` неактивен, `iptables`/`nft` INPUT без правил блокировки, `sshd :22` без source-IP ограничений; извне (сервер Germany `195.133.94.48`) :22 **открыт** → провайдерского whitelist нет. Причина сбоя — нестабильность клиентского интернета/прокси-VPN (Hiddify). **На сервере изменений не вносилось.** Инцидент закрыт; рекомендации по доступу команды — `docs/ssh_access_and_team_best_practices.md`. |
| 10.10.2026 ~21:05 | агент | plegkody (sudo) | **Включён файрвол UFW** (ранее отсутствовал): `default deny incoming` / `allow outgoing`, `IPV6=yes`, `DEFAULT_FORWARD_POLICY=ACCEPT`; разрешены входящие `22/tcp` (rate-limit), `80/tcp`, `443/tcp`; `systemctl enable ufw` (автозапуск). Установлен **`fail2ban`** (jail `sshd`, backend systemd; сразу забанил 4 IP). Проверка снаружи: открыты только `:22/:80/:443`; `8000/5455/3000/5678` — закрыты. Скрипт: `scripts/firewall_setup.sh`. |
| 10.10.2026 ~21:07 | агент | plegkody (sudo) | **IPv4-only** для sshd и nginx: `ssh.socket` override `/etc/systemd/system/ssh.socket.d/99-ipv4-only.conf` (`ListenStream=0.0.0.0:22` без `[::]`; SSH на сервере активируется через `ssh.socket`), `sshd_config.d/99-ipv4-only.conf` (`AddressFamily inet`); из `/etc/nginx/sites-available/default` убран `listen [::]:80 default_server`. `ss -lntp` без `[::]` на :22/:80/:443. |
| 10.10.2026 ~21:15 | агент | локально (репо) | Добавлен `docs/security.md` (план/инструкция/трекер по firewall и доступу), `scripts/firewall_setup.sh` (идемпотентный); ожидаемая политика записана в глобальный `servers.yaml` (`firewall:` у `metapromt-prod`/`metapromt-prod-test`); расширен глобальный навык `server-monitor` (секция Firewall, сверка с реестром, детект listener на `0.0.0.0`). Проверки: оба контура снаружи (portal 200, langfuse health 200, n8n 401), `certbot renew --dry-run` — успешно. |
| 10.10.2026 ~22:10 | агент | plegkody (sudo) | **Доступ для разработчиков** (уровень «Разработчик»; политика — `docs/team_access_policy.md`): созданы пользователи `dgutman` (uid 1003), `presentstan` (uid 1002) с публичными ключами с сервера `trendkey`; создана группа `metapromt-dev` (gid 1001); доп. группы `systemd-journal`, `adm`. Аддитивные ACL `metapromt-dev:rwX` (рекурсивно + default) на `/srv/metapromt/repos` и `/var/www/portal*.metapromt.ru` — владелец/группа (в т.ч. `www-data`) **не менялись**. Ограниченный sudo `/etc/sudoers.d/metapromt-dev`: restart `metapromt-api`/`metapromt-api-test`, `reload nginx`, read-only docker (`ps`/`logs`/`inspect`/`stats`/`compose ps|logs`). Установлены `acl`, `postgresql-client`. Проверено в login-контексте: чтение `.env`/`.env.test`/`.deploy.env`, запись в оба чекаута, `.venv`, UI — ок; `www-data` по-прежнему читает env. Полного sudo и группы `docker` у разработчиков нет. Скрипт: `scripts/team_access_setup.sh`. |
| 11.10.2026 ~07:52 | агент | plegkody (read-only) | **Аудит SSH-защиты** перед внедрением динамического whitelist (задача #113). UFW активен (`22 LIMIT`, `80/443 ALLOW`, deny in, IPv6 on); fail2ban активен (`banaction = nftables` → цепочка `inet f2b-table/f2b-chain`, hook input, priority `filter - 1`, срабатывает раньше INPUT); `ipset` не установлен, whitelist/pam_exec отсутствуют; sshd `MaxStartups 10:30:100`, `AddressFamily inet`, парольный вход и root включены; dev-пользователи `dgutman`/`presentstan` на месте. Ключевой вывод: ACCEPT в позиции 1 INPUT **не обходит** бан fail2ban (nft, priority -1) — нужен обход обеих защит (UFW-limit + fail2ban). **На сервере изменений не вносилось.** |
| 11.10.2026 ~07:55 | агент | read-only | Подтверждение класса проблемы #112: после серии быстрых SSH-подключений с рабочей станции доступ к `:22` на несколько минут пропал (ICMP проходит, TCP — нет); с внешнего IP (`ruvds-de`) порт открыт — сервер исправен, сработал ограничитель/клиентский путь. Через ~1 мин доступ восстановился. |
| 11.10.2026 ~07:59 | агент | локально (репо/задачи) | Заведена задача **#113** (org 1 MetaPromt, parent #112) + зеркало в локальном блокноте; в `docs/security.md` добавлен раздел §2.14 (динамический whitelist по образцу TrendKey, задачи T10–T14, версия v4); создан `docs/action_log.md` (лог действий на сервере). **На сервере изменений не вносилось.** |
| 11.10.2026 ~08:20 | агент | локально (репо/задачи/правила) | **Ревизия подхода** по результату независимого анализа: «тяжёлый» динамический whitelist (ipset/pam_exec/systemd) **отклонён**. `docs/security.md` §2.14 переписан на минимальные меры M1–M7 (версия **v5**); обновлены задача **#113** (комментарий «Ревизия подхода», новое описание, статус in_progress) и `docs/action_log.md`. Добавлено глобальное правило «Remote Server Access — Reuse, Don't Storm»; доработаны `platform_tasks.py` (мультиплексирование/лимиты, тесты) и `infra/tools/ssh.py` (`--batch`, тесты). **На сервере изменений не вносилось.** |
| 11.10.2026 ~11:03 | агент | plegkody (sudo) | **Лимит дескрипторов backend (`LimitNOFILE=65536`).** После инцидента **#115** (портал лежал — процесс упёрся в лимит 1024 из-за утечки соединений к LiteLLM) зафиксирован лимит в провижне и на обоих контурах. Проверка состояния: prod-юнит `metapromt-api` уже имел drop-in `/etc/systemd/system/metapromt-api.service.d/limits.conf` (soft/hard = `65536/65536`); **тест-юнит `metapromt-api-test` был НЕ исправлен** — soft-лимит `1024` (дефолт systemd `DefaultLimitNOFILE=1024:524288`). Создан аналогичный drop-in `/etc/systemd/system/metapromt-api-test.service.d/limits.conf`, `daemon-reload` + рестарт. Итог по `/proc/<pid>/limits`: оба процесса `Max open files 65536 65536`; `systemctl show -p LimitNOFILE` = 65536; health prod (`:8000`) и test (`:8001`) → `{"status":"ok"}`. В провижн добавлен `LimitNOFILE=65536` (`docs/full_bootstrap_runbook.md` §7.3) и раздел про оба юнита (`docs/contours_and_ports.md`). Задача **#134** (parent #115). |
