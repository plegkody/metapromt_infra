# Журнал действий на сервере — smartape-1 (metapromt.ru / контуры prod + test)

> Хронологический **лог операций**, выполненных на сервере `smartape-1` (registry key
> `metapromt-prod`): кто, когда (MSK), под каким пользователем, что именно сделано, каким
> способом и с какой проверкой — со ссылками на профильные документы и задачи.
>
> **Отличие от журнала `server.md` §6.** `server.md` §6 — сводный журнал *изменений* (что
> изменилось в конфигурации/сервисах). Этот файл — детальный *лог действий* (включая
> read-only операции, диагностику, решения и планы) с перекрёстными ссылками. Полная история
> изменений сервера с момента его создания — в `server.md` §6 (здесь не дублируется).
>
> **Когда дополнять.** После **любой** операции на сервере (в т.ч. read-only диагностики)
> добавляется запись; сюда же попадают решения/планы, влияющие на сервер, со ссылкой на задачу.

## Формат записи

```
### <DD.MM.YYYY HH:MM MSK> — <краткое название>
- Актор / пользователь: агент (или оператор); учётка на сервере (plegkody / root).
- Тип: изменение | read-only | план.
- Действие: что выполнено (команды / суть).
- Результат: факты и выводы (что показали команды).
- Ссылки: server.md §6, docs/*, задача #NNN, коммит.
```

---

## Историческое (до 10.10.2026)

Полная история сервера (развёртывание, DNS, права, инциденты) велась в `../server.md` §6.
Отдельные записи здесь не дублируются; ссылка на источник — по каждой записи ниже.

## 10.10.2026 — развёртывание контуров и базовый харденинг (сводка)

| Время (MSK) | Тип | Действие | Ссылки |
|---|---|---|---|
| ~17:00–19:20 | изменение | Развёрнут прод-контур (nginx+certbot, Docker, PostgreSQL+AGE, Langfuse v3, FastAPI, React UI, n8n) по runbook. | `server.md` §6; `docs/full_bootstrap_runbook.md` |
| ~19:20 | изменение | Развёрнут тестовый контур (isolated ports/containers/DB). | `server.md` §6; `docs/contours_and_ports.md` |
| ~20:20 | read-only | Расследование инцидента «нестабильное SSH»: сбои не воспроизводятся (25/25); причина — клиент/VPN. Изменений нет. | `docs/ssh_connectivity_incident_2026-10-10.md` |
| ~21:05 | изменение | Включён **UFW** (deny incoming / allow 22 limit, 80, 443; IPV6=yes; forward ACCEPT; autostart). Установлен и включён **fail2ban** (jail sshd). | `server.md` §6; `docs/security.md`; `scripts/firewall_setup.sh` |
| ~21:07 | изменение | sshd/nginx переведены на **IPv4-only** (`ssh.socket` override, `AddressFamily inet`, убран `listen [::]:80`). | `server.md` §6; `docs/security.md` |
| ~22:10 | изменение | Доступ разработчиков (`dgutman`, `presentstan`): пользователи + ключи с trendkey, группа `metapromt-dev`, ACL, ограниченный sudo, группы `systemd-journal`/`adm`, `psql`. | `docs/team_access_policy.md`; `scripts/team_access_setup.sh` |

## 11.10.2026 — аудит перед динамическим whitelist (рабочий поток задачи #113)

### 11.10.2026 07:52 MSK — Read-only аудит SSH-защиты
- Актор / пользователь: агент; `plegkody` (`ssh smartape-1`, `sudo`).
- Тип: read-only.
- Действие: собран срез защиты — `ufw status verbose`, `fail2ban-client status sshd`,
  `ipset list -n`, `sshd -T`, `id plegkody/dgutman/presentstan`, `iptables -S INPUT`,
  `nft list tables`, `nft list ruleset`, `/etc/fail2ban/jail.d/*`, `/etc/pam.d/sshd`.
- Результат:
  - UFW активен: `22/tcp LIMIT`, `80/443 ALLOW`, default deny, IPv6 rules present.
  - fail2ban активен: jail `sshd`, 3 IP в бане, 251 всего; **`banaction = nftables`** — бан
    реализован цепочкой `inet f2b-table/f2b-chain` (hook input, priority `filter - 1`).
  - `ipset` **не установлен** (`command not found`); динамического whitelist нет; pam_exec нет.
  - sshd: `AddressFamily inet`, `MaxStartups 10:30:100`, `MaxAuthTries 6`, пароль и root **включены**.
  - dev-пользователи `dgutman` (1003), `presentstan` (1002) существуют; группы корректны.
- Ссылки: `docs/security.md` §2.14; задача #113.

### 11.10.2026 07:55 MSK — Проверка доступности SSH (подтверждение класса задачи #112)
- Актор / пользователь: агент; с рабочей станции + внешняя точка (Германия, `ruvds-de`).
- Тип: read-only.
- Действие: серия `ssh … "echo OK"` подряд; `Test-NetConnection …:22`; проверка TCP/22 с
  независимого внешнего IP (`ruvds-de`).
- Результат: после серии быстрых SSH-подключений прямой доступ `:22` с рабочей станции на
  несколько минут пропал (таймаут), при этом с `ruvds-de` порт **открыт** (TCP `PROD22_OPEN`),
  ICMP проходит; через ~1 мин прямой доступ восстановился. Это воспроизводит класс проблемы
  #112 (ложная блокировка доверенной машины при всплеске подключений). Сервер исправен.
- Ссылки: задача #112; `docs/ssh_connectivity_incident_2026-10-10.md` (§11).

### 11.10.2026 07:59 MSK — Заведена задача #113
- Актор: агент.
- Тип: план.
- Действие: создана задача на проде (org 1 MetaPromt) + зеркало в локальном блокноте:
  **#113** «SmartApe (prod): динамический IP-whitelist SSH-доступа разработчиков (по образцу
  TrendKey)», type improvement, priority high, parent #112, status todo.
- Ссылки: задача #113 (продуктив, org MetaPromt); локальный блокнот `D:\METAPROMPT\WORK\Tasks`.

### 11.10.2026 08:05 MSK — Документирование плана
- Актор: агент.
- Тип: план.
- Действие: в `docs/security.md` добавлен раздел §2.14 (динамический whitelist по образцу
  TrendKey) + задачи T10–T14 + версия v4; создан этот файл `docs/action_log.md`.
- Результат: зафиксирован ключевой технический вывод (fail2ban = nftables, priority -1 →
  ACCEPT в позиции 1 INPUT не обходит бан); MaxStartups — только документируется.
- Ссылки: `docs/security.md` §2.14; задача #113.

### 11.10.2026 08:15 MSK — Ревизия подхода (решение оператора + независимый анализ)
- Актор / пользователь: оператор + агент; на сервере — без операций.
- Тип: план (решение).
- Действие: по результату независимого анализа «тяжёлый» динамический whitelist (ipset + pam_exec
  + правка firewall + самописный systemd) **отклонён**. Обновлены: задача **#113** (комментарий
  «Ревизия подхода» + новое описание M1–M7, статус `in_progress`), `docs/security.md` §2.14
  (версия **v5**, задачи T10–T14).
- Результат: план переведён на минимальные меры — аудит-первым, root-cause на клиенте,
  SSH-харденинг, затем одно серверное изменение (по необходимости).
- Ссылки: задача #113; `docs/security.md` §2.14.

### 11.10.2026 08:18 MSK — Глобальное правило и доработка скриптов (без изменений на сервере)
- Актор / пользователь: агент; локально (репо/глобальные правила).
- Тип: план/код.
- Действие: в глобальный `AGENTS.md` добавлено правило «Remote Server Access — Reuse, Don't
  Storm» (батчинг, мультиплексирование где поддерживается, лимит параллелизма, backoff).
  Доработаны `platform_tasks.py` (мультиплексирование SSH на не-Windows + env-настройки; тесты)
  и `metapromt_infra/tools/ssh.py` (режим `--batch` — один локальный скрипт за одно соединение;
  тесты). Проверено: `OpenSSH_for_Windows_9.5p2` не поддерживает `ControlMaster`.
- Результат: устраняется root-cause всплесков SSH-подключений со стороны клиента.
- Ссылки: глобальный `AGENTS.md`; `platform_tasks.py`; `tools/ssh.py`; задача #113.

## План — задача #113 (после ревизии)

Дальнейшие операции на сервере (аудит M1, при необходимости одно серверное изменение M4,
SSH-харденинг M3) будут добавляться сюда по мере выполнения. «Тяжёлый» whitelist — не делаем.

## 11.10.2026 — лимит дескрипторов backend (задача #134, parent #115)

### 11.10.2026 11:03 MSK — Закрепление `LimitNOFILE=65536` (prod + test)
- Актор / пользователь: агент; `plegkody` (`ssh smartape-1`, `sudo`).
- Тип: изменение.
- Контекст: инцидент **#115** — портал был недоступен из-за того, что backend упёрся в лимит
  дескрипторов `1024` при утечке соединений к LiteLLM. Живой фикс на проде (drop-in + рестарт)
  уже существовал, но не был зафиксирован в провайжене; тест-контур исправлен не был.
- Действие:
  - read-only проверка: `ls/cat /etc/systemd/system/<unit>.service.d/*.conf`,
    `systemctl show <unit> -p LimitNOFILE`, `grep 'Max open files' /proc/<pid>/limits`;
  - создан drop-in `/etc/systemd/system/metapromt-api-test.service.d/limits.conf`
    (`[Service]` + `LimitNOFILE=65536`; prod-drop-in `metapromt-api.service.d/limits.conf` уже был);
  - `systemctl daemon-reload` + `systemctl restart metapromt-api-test`.
- Результат:
  - prod `metapromt-api`: soft/hard `65536/65536` (было — drop-in уже стоял);
  - test `metapromt-api-test`: **было** soft/hard `1024/524288` (дефолт systemd
    `DefaultLimitNOFILE=1024:524288`) → **стало** `65536/65536`;
  - `systemctl is-active` оба `active`; health `:8000` и `:8001` → `{"status":"ok"}`.
- Репозиторий: провайжн обновлён — `docs/full_bootstrap_runbook.md` §7.3 (строка `LimitNOFILE=65536`
  в юните + пояснение) и `docs/contours_and_ports.md` (раздел про оба backend-юнита).
- Ссылки: `server.md` §6; `docs/full_bootstrap_runbook.md` §7.3; `docs/contours_and_ports.md`;
  задача **#134** (parent **#115**).

## 11.10.2026 — deploy keys для автономного git pull (задача #144)

### 11.10.2026 13:15 MSK — Генерация deploy keys (prod + test)
- Актор / пользователь: агент; `plegkody` (`ssh metapromt-prod`).
- Тип: изменение.
- Контекст: после релиза 11.10 выяснилось, что `git pull` на сервере работал **только** за счёт
  форвардинга SSH-агента — собственного приватного ключа у сервера нет, а постоянный канал
  `metapromt-prod` агент не форвардит (нужен `-A`). Это хрупко (cron/CI/другой оператор/перезапуск
  агента) и менее безопасно (проброшенный агент даёт доступ ко всему GitHub-аккаунту). Задача **#144**.
- Действие:
  - сгенерированы **отдельные** ed25519-ключи для прод- и тест-чекаута:
    `~/.ssh/metapromt_deploy_prod`, `~/.ssh/metapromt_deploy_test` (private 600, `.pub` 644);
  - в обоих чекаутах выставлен `core.sshCommand` на свой ключ — **без** `IdentitiesOnly`,
    чтобы сохранить fallback на ssh-агент (переход не ломает текущий pull);
  - проверки: `ssh -T git@github.com` (через агент) → `Hi plegkody!` (регрессии нет); прямой
    `ssh -i ~/.ssh/metapromt_deploy_prod -o IdentitiesOnly=yes -T git@github.com` пока
    `Permission denied (publickey)` — ключ ещё не добавлен в GitHub.
- Результат: публичные ключи переданы оператору для добавления в GitHub как **Deploy keys**
  (read-only). После добавления `git pull` работает автономно, без агента.
- Провайжн: `docs/full_bootstrap_runbook.md` §7.0 — новый «Вариант 0 (рекомендуется): Deploy key»;
  Вариант A (agent forwarding) понижен до временного.
- Ссылки: `server.md` §6; `docs/full_bootstrap_runbook.md` §7.0; задача **#144**.

## 11.10.2026 — пул соединений к БД (задача #161)

### 11.10.2026 ~22:00 MSK — Включение `POSTGRES_USE_CONNECTION_POOL` в провижне (значение задано; рестарт отложен)
- Актор / пользователь: агент; `plegkody` (`ssh metapromt-prod`). Правка — только `be/.env` (git-ignored, на сервере).
- Тип: изменение (значение зафиксировано; активация — рестартом).
- Контекст: разбор рекомендации после инцидента **#115** (утечка дескрипторов). Пул соединений в `DatabasePostgres` — **opt-in** и исторически включался **только** через `scripts/worker_split.sh enable` (drop-in `split.conf`). Текущий прод — новый сервер в **COMBINED-режиме** (один процесс, нет `split.conf`, нет `metapromt-worker`) → пул никогда не включался; в `full_bootstrap_runbook.md` §7.2 переменная вообще отсутствовала. При пуле ВЫКЛ приложение открывает новое TCP-соединение на каждую операцию — это прямо усиливает класс сбоя #115 (упор в лимит дескрипторов) и приближает к `max_connections`.
- Действие:
  - в прод `be/.env` добавлен `POSTGRES_USE_CONNECTION_POOL=true` через `env_file_tool patch` (точечно; бэкап `.env.bak.<ts>`; значение `true` — не секрет);
  - провайжн обновлён: `docs/full_bootstrap_runbook.md` §7.2 — переменная помечена **обязательной для production** (независимо от split/combined);
  - правило проекта `AGENTS.md` (раздел «Concurrency & Process Architecture») — секция DB connection pool переписана на «**MANDATORY ON in production**».
- Результат: значение задано, ключ присутствует в `.env` (count=1). **Активация требует рестарта** `metapromt-api` — отложена до явного подтверждения оператора. Проверка после рестарта: `/health` → ok, `/health/pool` → enabled (busy/idle в пределах max), в логе нет ошибок AGE (`prepared statement`).
- Ссылки: `server.md` §6; `docs/full_bootstrap_runbook.md` §7.2; задача **#161**; связано #115.

## 13.10.2026 — web/worker split на prod + test (задача #312)

### 13.10.2026 ~08:40 MSK — Включение split на обоих контурах (`worker_split.sh`)
- Актор / пользователь: агент; `plegkody` (`ssh metapromt-prod`, sudo NOPASSWD).
- Тип: изменение.
- Контекст: инцидент **#296** (memory_guard выключил единственного агента из-за роста RSS единственного процесса uvicorn). Новый сервер был развёрнут в **COMBINED**-режиме (один процесс) — регресс относительно прежнего прода, где split работал (`metapromt_infra: servers/_archive/metapromt-vm-ru-1/docs/web_worker_split.md`). Задача **#312**.
- Действие:
  - скрипт `scripts/worker_split.sh` **обобщён** параметрами `API_HOST`/`API_PORT` (жёстко зашитый порт 8000 мешал тест-контуру на 8001); для запуска залит в `/tmp` (tracked-файл серверного чекаута НЕ правился — доедет штатно через коммит→pull);
  - прод: `worker_split.sh enable` → drop-in `split.conf` (`ExecStart uvicorn ... --workers 3`, `RUN_BACKGROUND_WORKERS=false`, `POSTGRES_USE_CONNECTION_POOL=true`) + юнит `metapromt-worker` (enabled+started);
  - тест: то же с `API_SERVICE=metapromt-api-test WORKER_SERVICE=metapromt-worker-test ... API_PORT=8001` → `metapromt-worker-test`;
  - существующий drop-in `limits.conf` (LimitNOFILE=65536, #134) сохранён (drop-in-ы складываются).
- Результат: `/health` ok на 8000 и 8001; web-логи «Background workers disabled in this process» (по каждому из 3 воркеров); worker-логи «Background worker process started»; `ss` слушает `127.0.0.1:8000`/`:8001`. Ресайклинг НЕ включался (его не было и в прежней конфигурации).
- Провайжн: `docs/full_bootstrap_runbook.md` §7.3.1 (новый обязательный шаг для prod и test). Платформа: `docs/dev/contours_and_deployment.md` (v2), `docs/dev/perf_nonblocking_background_and_worker_split.md`.
- Ссылки: `server.md` §6; `docs/full_bootstrap_runbook.md` §7.3.1; задачи **#296**, **#302**, **#312**.

## 13.10.2026 — анализ роста памяти: A/B арен (задача #296)

### 13.10.2026 ~08:50 MSK — Эксперимент `MALLOC_ARENA_MAX=2` (A/B)
- Актор / пользователь: агент; `plegkody` (`ssh metapromt-prod`, sudo).
- Тип: изменение (временный эксперимент; откат — удаление drop-in).
- Контекст: первый проход анализа роста RSS (задача **#296**). Ведущая гипотеза — фрагментация malloc-арен glibc (много потоков, дефолт до 8×12 арен); Python-уровневых утечек и роста fd не найдено, активность низкая.
- Действие: созданы systemd drop-in `arenas.conf` (`Environment=MALLOC_ARENA_MAX=2`) для `metapromt-api` и `metapromt-worker` (каталог `.service.d` у worker создан — его не было); `daemon-reload` + рестарт обоих. **Тест-контур оставлен контролем** (дефолтные арены).
- Результат: env обоих процессов содержит `MALLOC_ARENA_MAX=2`; `/health` = ok; запущен сэмплер `memwatch` (systemd transient, пишет per-unit/per-pid RSS раз в минуту в `/tmp/memwatch.log`).
- Откат: удалить `/etc/systemd/system/metapromt-{api,worker}.service.d/arenas.conf`, `daemon-reload`, рестарт.
- Ссылки: `server.md` §6; задача **#296**.

## 13.10.2026 — тест-контур: отключены синхронизации CS-Cart/RetailCRM (задача #296)

### 13.10.2026 ~09:20 MSK — Очистка периодических заданий тест-контура
- Актор / пользователь: агент; `plegkody` (docker exec в `metapromt-age-test`).
- Тип: изменение (данные тест-контура).
- Контекст: тест-контур гонял ежечасный CS-Cart-синк (падал — 3 успешных из 44 за 2 дня), создавал шум/нагрузку. Решение оператора: на тесте внешние синхронизации и интеграции не нужны.
- Действие (схема `metapromt`, контейнер `metapromt-age-test`):
  - удалены плановые run-ы **102** (wf 45 `cscart_catalog_sync`, daily) и **110** (wf 46 `cscart_stock_sync`, hourly) вместе с их step_runs (14 шт.);
  - деактивированы периодические workflow org 2: **45, 46, 47, 48** (`is_active=false`);
  - интеграции org 2 `cscart` (id 5) и `retailcrm` (id 6) — уже `active=false` (подтверждено).
- Результат: `workflow_runs.status='scheduled'` на тесте = **0**; periodic workflows = false; интеграции = false.
- Провайжн/навык: в навык `backup-import` добавлен §7 «Пост-импорт на тестовый контур — отключить плановые задания и интеграции» (со списком).
- Ссылки: задача **#296**; навык `backup-import`.

## 13.10.2026 — Nginx: проксирование внешних ссылок `/sharing/` и `/public/` (регресс; задача #328)

### 13.10.2026 ~14:53 MSK — включение проксирования внешних ссылок (prod + test)
- Актор / пользователь: агент; `plegkody` (sudo).
- Тип: изменение (конфигурация nginx на сервере).
- Контекст / инцидент: при создании демостенда МузZone публичная ссылка `portal.metapromt.ru/sharing/<token>` не работала — nginx отдавал HTML (SPA-fallback) вместо JSON («Unexpected token '<' … is not valid JSON»). Бэкенд напрямую (`127.0.0.1:8000/sharing/...`) отвечал корректным JSON.
- Корневая причина: в vhost'ах `portal.metapromt.ru` (:8000, prod backend) и `portal.test.metapromt.ru` (:8001, test backend) в бэкенд проксировался **только** префикс `/api/`. Роутеры `sharing` и `public_chat` смонтированы в корне FastAPI (без `/api/v1`), поэтому `/sharing/…` и `/public/…` попадали в `location /` → `try_files … /index.html`. На прежнем проде `portal.metapromt.com` блоки `/sharing/` и `/public/` были настроены; при миграции на SmartApe (новый runbook проксировал только `/api/`) они потерялись — регресс.
- Действие:
  - в оба vhost добавлены `location ^~ /sharing/` и `location ^~ /public/` с `proxy_pass http://127.0.0.1:{8000|8001}` (buffering off, таймауты 3600s);
  - добавлен `location = /widget.js` (CORS `*`) и `add_header Access-Control-Allow-Origin "*"` для `/assets/` — статика встроенного чат-виджета тянется сторонним сайтом (задача #447);
  - бэкапы: `/etc/nginx/sites-available/portal.metapromt.ru.bak.<ts>` и `...portal.test.metapromt.ru.bak.<ts>`.
- Проверка: `nginx -t` ok, `systemctl reload nginx`. `https://portal.metapromt.ru/sharing/<token>/resolve` → `200 application/json` (резолв демостенда «МузZone»); `https://portal.test.metapromt.ru/sharing/<token>/resolve` → `200 application/json` (`sandbox_access`). Публичные `/sharing/…` и `/public/…` теперь доходят до бэкенда.
- Провайжн: `docs/full_bootstrap_runbook.md` §8 — добавлен обязательный шаг (проксирование `/sharing/` и `/public/`) и `>>>DONE`; таблица «Статус прохождения» дополнена строкой.
- Ссылки: задача **#328**; связанные #447 (CORS виджета), #299 (чат-виджет).

## 14.10.2026 — PolygonPlast (org 7): пересоздание организации, парсинг сайта, Playwright deps (задачи #336, #337)

> Контекст: прежний прод (metapromt.com) погиб в аварии дата-центра; данные компании «Полигон Пласт»
> (бывш. org 70) утеряны без бэкапа. На новом проде компания пересоздана и запущен повторный парсинг сайта.

### 14.10.2026 ~03:18 MSK — Создание организации «Полигон Пласт» (org 7)
- Актор / пользователь: агент; портальный API (`POST /organizations`, суперадмин `superadmin@metapromt.ru`).
- Тип: изменение (данные портала).
- Действие: создана подчинённая организация `id=7` «Полигон Пласт» (`full_name` «ООО «Полигон Пласт»», `short_name`/`folder_name` `polygonplast`, `main_org_id=1` MetaPromt), проставлено описание; сервисом засеяны default workflow и область по умолчанию.
- Результат: org 7 видна на портале; `organizations` = 1 MetaPromt + 2 МузZone + 3 3Keys + 4 Bausch & Lomb + 5 UCB + 6 Септолит + 7 Полигон Пласт.
- Ссылки: задача **#336**.

### 14.10.2026 ~03:22 MSK — Запуск полного парсинга polygonplast.ru (run 199 → run 200)
- Актор / пользователь: агент; портальный MCP/API (`POST /organizations/7/processes/web-scrape/start`).
- Тип: изменение.
- Действие: процесс `web_scrape` для org 7: `site_url=https://polygonplast.ru`, `save_html=true` (Markdown+HTML), `download_images=true`, полное покрытие (сидинг карты из `sitemap.xml`), без обогащения. Первый запуск (run 199) отменён — браузер не стартовал (см. ниже).
- Результат: run 200 — `init_session` и `collect_structure` завершены, обнаружено **792 страницы** (791 из sitemap); идёт `scrape_pages` (ориентир ~4–5 ч). Документы страниц создаются (Markdown+HTML).
- Примечание: **картинки как файлы не сохраняются** в фазе 1 (флаг `download_images` в текущем коде фазы 1 не используется); скачивание/привязка картинок — фаза 2 (`web_enrich`). Решение оператора: оставить картинки на обогащение.
- Ссылки: задача **#336**.

### 14.10.2026 ~03:25 MSK — Установка системных библиотек Playwright (задача #337)
- Актор / пользователь: агент; `plegkody` (`ssh metapromt-prod`, `sudo -n`).
- Тип: изменение (пакеты ОС на прод-сервере).
- Контекст: браузерный парсинг падал на каждой странице — `playwright._impl._errors.TargetClosedError` + `chrome-headless-shell: error while loading shared libraries: libnspr4.so: cannot open shared object file`. Реальная причина — отсутствовали **системные** библиотеки (13 шт.: `libnss3`, `libnspr4`, `libatk-1.0`, `libatk-bridge-2.0`, `libXcomposite`, `libXdamage`, `libXfixes`, `libXrandr`, `libgbm`, `libxkbcommon`, `libasound`, `libatspi` и др.). Новый сервер не выполнил шаг `playwright install-deps` при бутстрапе (браузерные бинарники `chromium-1243`/`chromium_headless_shell-1243` стояли в `/srv/metapromt/platform_data/playwright_browsers`, но системных библиотек не было).
- Действие: `sudo /srv/metapromt/repos/metapromt_platform/.venv/bin/python -m playwright install-deps chromium` (apt: `libnss3`, `libnspr4`, `libatk*`, `libgbm`, `libasound`, `xvfb` и пр.).
- Результат: `ldd` обеих chrome-сборок — «all libs present»; тестовый рендер `https://polygonplast.ru` через Chromium — заголовок страницы получен. Парсинг (run 200) пошёл штатно.
- Провайжн (durable-фикс): в платформенном репо добавлен идемпотентный `scripts/install_playwright_browsers.sh` (учитывает `PLAYWRIGHT_BROWSERS_PATH` из `be/.env`, ставит `install-deps` + `install` + проверяет запуск) и вызов из `scripts/deploy_after_pull.sh` после `pip install`; в этом репо — `docs/full_bootstrap_runbook.md` §7.1.1 (новый обязательный шаг) и §7.6 (автодеплой).
- Ссылки: `server.md` §6; `docs/full_bootstrap_runbook.md` §7.1.1, §7.6; задачи **#336** (парсинг), **#337** (фикс развёртывания).

## 14.10.2026 — доступ разработчиков к Docker (задача #341)

### 14.10.2026 ~09:55 MSK — Выдача группы `docker` разработчикам (prod + test)
- Актор / пользователь: агент; `plegkody` (`ssh metapromt-prod`, `sudo`).
- Тип: изменение (права доступа на сервере).
- Контекст: Дарья (`dgutman`) сообщила, что на проде нет доступа к Docker — обычный `docker ps` падает с `permission denied ... /var/run/docker.sock`. Причина: dev-пользователи (`dgutman`, `presentstan`) состояли в `metapromt-dev`/`systemd-journal`/`adm`, но **не в группе `docker`**; по политике им был разрешён только read-only Docker через `sudo` (`/etc/sudoers.d/metapromt-dev`). Оператор решил выдать полный доступ к Docker.
- Действие: `sudo usermod -aG docker dgutman` и `sudo usermod -aG docker presentstan` (группа `docker` gid 987). Перелогин не требуется на стороне сервера — членство подхватывается при следующем входе разработчика.
- Результат (проверка в login-контексте, `sudo su - <user> -c 'docker ps'`): у обоих в `id` появилась `987(docker)`, `docker ps` возвращает контейнеры **без `sudo`**. `getent group docker` → `plegkody,dgutman,presentstan`.
- Важные последствия (зафиксированы в политике): группа `docker` **= root-эквивалент** (можно смонтировать ФС хоста внутрь контейнера); контуры **prod и test на одном сервере** (один Docker daemon/сокет), поэтому доступ получается **сразу к обоим** и на уровне группы **не разграничивается**.
- Откат: `sudo gpasswd -d <user> docker` (+ перелогин разработчика).
- Провайжн: `scripts/team_access_setup.sh` — в `usermod -aG` dev-пользователей добавлена группа `docker`; политика — `docs/team_access_policy.md` (матрица §2, §3, §4).
- Ссылки: `server.md` §6; `docs/team_access_policy.md`; задача **#341**.

## 21.10.2026 — gzip для статики UI (задача #410)

### 21.10.2026 ~18:20 MSK — включён gzip для JS/CSS/JSON
- Актор / пользователь: агент; `plegkody` (`ssh metapromt-prod`, `sudo`).
- Тип: изменение (конфигурация nginx).
- Контекст: в stock-конфиге Ubuntu `gzip on` есть, но `gzip_types` закомментирован — сжимался только `text/html`, а `JS`/`CSS` уходили сырыми (на фронте это ~13 МБ вместо ~2,7 МБ, задача #410).
- Действие: в `/etc/nginx/nginx.conf` блок gzip раскомментирован и расширен — `gzip_vary on`, `gzip_proxied any`, `gzip_comp_level 6`, `gzip_min_length 1024`, типы `text/plain text/css text/xml text/javascript application/json application/javascript application/x-javascript application/xml application/xml+rss image/svg+xml application/manifest+json application/wasm font/woff font/woff2`. Бэкап `nginx.conf.bak.20261021181901`. `nginx -t` ok, `systemctl reload nginx`.
- Результат (прод-UI): `client-D8YX4XIP.js` 192 938 → 60 479 Б, `main-DdpITX2g.js` 5 585 → 2 678 Б, `main-RbKIHRsd.css` 3 438 → 656 Б; во всех ответах `Content-Encoding: gzip`.
- Откат: вернуть бэкап `nginx.conf.bak.20261021181901` и `systemctl reload nginx`.
- Провайжн: `docs/full_bootstrap_runbook.md` §2.4 (+ упоминание в обязательном шаге по vhost портала).
- Ссылки: `server.md` §6; `docs/full_bootstrap_runbook.md` §2.4; задача **#410**.

## 21.10.2026 — Telegram-контур бота: env n8n и маршрут шлюза (задачи #411, #446)

### 21.10.2026 ~18:35 MSK — переменные TG в n8n + перевод маршрута шлюза на новый домен
- Актор / пользователь: агент; `plegkody` (`sudo` на `metapromt-prod` и `metapromt-ruvds-de`).
- Тип: изменение (конфигурация prod n8n + конфигурация шлюза на немецком сервере).
- Контекст: контур бота собран и импортирован в n8n, но выключен. Двух вещей не хватало: (1) переменных `TG_*` в `/srv/metapromt/prod/n8n/.env`; (2) шлюз на `ruvds-de` продолжал слать апдейты на **мёртвый** `n8n.metapromt.com` (старый сервер 84.252.143.236), из-за чего в `error.log` шлюза было 468 записей `Webhook target backend is unavailable`.
- Действие:
  - `/srv/metapromt/prod/n8n/.env` — добавлены `TG_API_URL=https://proxy.codoproject.ru`, `TG_GATEWAY_SECRET` (из маршрута `metapromt_ai_bot` шлюза), `TG_BOT_TOKEN` (бот `@MetaPromtAi_Bot`, id `8214455919`; уже присутствует в `ALLOWED_BOT_TOKENS`). `docker compose up -d` → контейнер `n8n-prod` пересоздан, env подхвачен.
  - `/opt/telegram-gateway/.env` (ruvds-de) — в `WEBHOOK_ROUTES_JSON` маршруты `metapromt_ai_bot` и `metapromt_qr` переведены на `https://n8n.metapromt.ru/webhook/tg-onboarding` (бэкап `.bak.20261021152008`), `systemctl restart telegram-gateway`.
- Результат: маршруты шлюза указывают на `.ru`; `getMe` через `https://proxy.codoproject.ru` → 200; в контейнере n8n `TG_API_URL=https://proxy.codoproject.ru`, секрет 32 символа, токен с ожидаемым bot id. `https://n8n.metapromt.ru/webhook/tg-onboarding` отдаёт 404 — это **ожидаемо**, пока воркфлоу `wf-06-tg-onboarding` выключен; после включения станет рабочим.
- Важно: «виртуального токена» шлюза не существует — n8n использует **настоящий** токен бота, а шлюз проверяет его по списку `ALLOWED_BOT_TOKENS`. Дополнительно регистрировать/выпускать ничего не нужно.
- Откат: убрать `TG_*` из n8n `.env` и перезапустить контейнер; вернуть бэкап `WEBHOOK_ROUTES_JSON` и перезапустить `telegram-gateway`.
- Ссылки: `server.md` §6; задачи **#411**, **#446**.

## 21.10.2026 — доступ разработчиков к runtime-env контуров

### 21.10.2026 ~18:45 MSK — ACL на env-файлы n8n / langfuse / postgres
- Актор / пользователь: агент; `plegkody` (`sudo`).
- Тип: изменение (права доступа на сервере).
- Контекст: существующий ACL `metapromt-dev` покрывал `/srv/metapromt/repos` и `/var/www/portal*.metapromt.ru`, но **не** runtime-конфиги контуров. Из-за этого Дарья не могла вписать токен бота в `/srv/metapromt/prod/n8n/.env` (файл 600, владелец `plegkody`) и ждала оператора.
- Действие: `setfacl -R -m g:metapromt-dev:rwX` и `-d` (default) на `/srv/metapromt/prod/n8n` и `/srv/metapromt/test/n8n`; `setfacl -m g:metapromt-dev:rw` на `.env` в `prod|test/{langfuse,postgres}`. Владелец/группа файлов не менялись.
- Результат: в login-контексте `su - dgutman` читаются `prod/n8n/.env` и `test/n8n/.env`; рабочий доступ к Docker у dev-пользователей уже есть (см. 14.10.2026).
- Откат: `setfacl -R -x g:metapromt-dev <dir>` (и `-x` для default), `setfacl -x g:metapromt-dev <file>`.
- Провайжн: `docs/team_access_policy.md` (§2, §4).
- Ссылки: `server.md` §6; `docs/team_access_policy.md`.

## 21.10.2026 — релиз UI-темы 3Keys (прод + тест)

### 21.10.2026 ~22:00–22:03 MSK — деплой темы 3Keys, включение для org 3
- Актор / пользователь: агент; `plegkody` (`sudo`).
- Тип: изменение (релиз платформы на обоих контурах).
- Контекст: задача #591 — новая брендованная тема `3keys` (светлая и тёмная) в UI + `ALLOWED_THEMES` на бэкенде.
- Действие: `git pull` в `/srv/metapromt/repos/metapromt_platform` (коммиты `a829f6a0` темы и `6cb14eab` из соседней задачи) → `deploy_after_pull.sh` для прода; тестовый контур раскатан отдельно (`rsync ui/dist` → `/var/www/portal.test.metapromt.ru`, рестарт `metapromt-api-test`), т.к. `.deploy.env` покрывает только прод. Тема включена для главной организации 3Keys (org 3) на обоих контурах через `PUT /organizations/3/gui-settings/theme`.
- Сетевой нюанс: `npm ci` падал `ETIMEDOUT` — сервер резолвит `registry.npmjs.org` только в IPv6 без рабочего маршрута. Обошли `NODE_OPTIONS=--dns-result-order=ipv4first` + `npm_config_offline=true` (кэш). Шаг `install_playwright_browsers.sh` в `--force` завис и был остановлен (браузеры уже установлены).
- Результат: health прод `:8000` и тест `:8001` → 200; в ассетах обоих контуров `theme-3keys` и Montserrat; `GET …/gui-settings/theme` → `3keys`.
- Откат: `PUT /organizations/3/gui-settings/theme {"theme":"default"}`; полный откат кода — `git revert` коммита темы + повторный деплой.
- Провайжн: `metapromt_platform: docs/dev/deploy_selective_restart.md` (раздел Known pitfalls), `docs/dev/ui_themes_multiorg_design.md` §2.8.
- Ссылки: задача #591; `server.md` §6.

## 27.11.2026 - отзыв доступов разработчиков (инцидент #1594)

### 27.11.2026 ~08:15-08:25 MSK - dgutman/presentstan: полный отзыв на prod
- Кто/откуда: агент; `plegkody` (`sudo`).
- Зачем: повторная кража OpenAI-ключа (#1594) — убрать доступы разработчиков.
- Что: ключи в `/home/dgutman/.ssh/authorized_keys` и `/home/presentstan/.ssh/authorized_keys`
  закомментированы (бэкапы в `/root`); оба удалены из `docker`, `adm`, `systemd-journal`,
  `metapromt-dev`; `passwd -l`; shell `nologin`; активная сессия dgutman завершена; sudoers-записей нет.
- Проверка: `passwd -S` = `L`; `id` — только своя группа + `users`; `getent group docker` — только
  `plegkody`; `ssh-keygen -lf` — активных ключей нет.
- Ссылки: инцидент #1594; `metapromt-ruvds-de/docs/openai_key_incident_2026-11-27.md`;
  `docs/team_access_policy.md`.

## 28.11.2026 - восстановление доступов разработчиков на prod

### 28.11.2026 ~16:29 MSK - dgutman/presentstan: доступ на prod возвращён
- Кто/откуда: агент; `plegkody` (`sudo`).
- Зачем: по запросу оператора вернуть доступы на прод (на `ruvds-de` остаются отозванными).
- Что: ключи восстановлены из `/root/dgutman.authorized_keys.bak.20261127_082311` и
  `/root/presentstan.authorized_keys.bak.20261127_082311`; shell `/bin/bash`; группы `docker`, `adm`,
  `systemd-journal`, `metapromt-dev`; комментарий ключа presentstan исправлен на `presentstan@gmail.com`.
- Пароли остаются заблокированы (аккаунты без пароля, вход по ключу). Sudoers-записей у них нет.
- Проверка: `ssh-keygen -lf` — ключи активны; `id` — группы возвращены; `getent group docker` —
  `plegkody,dgutman,presentstan`; `getent passwd` — shell `/bin/bash`.
- Внимание: `docker` = root; это первое, что нужно урезать при пересмотре политики доступов.
- Ссылки: инцидент #1594; `metapromt-ruvds-de/docs/openai_key_incident_2026-11-27.md`.

## 24.12.2026 — восстановление ежечасных бэкапов прод-контура (инцидент #2054)

### 24.12.2026 ~18:20–19:40 MSK — очистка `/tmp/contour_backup` и профилактика повторения
- Кто/откуда: агент; `plegkody` (Mac Mini → `ssh metapromt-prod`, без `sudo`: каталоги принадлежат `plegkody`).
- Тип: инцидент / восстановление (staging бэкапов контура на сервере).
- Корневая причина: `/tmp` на сервере — tmpfs 32 ГБ. Упавший `backup_create` оставляет в `/tmp/contour_backup/<backup_id>` staging-каталог (дампы + частично записанный `org_files.tar.gz`, 11–13 ГБ), а очистка (`find … -mmin +180`) срабатывает только через 3 часа. Несколько фейлов подряд заняли 26 ГБ из 32 → `gzip: stdout: Disk quota exceeded` на `org_files` и `env_files`; застрявшие каталоги не удалялись, состояние стало самоподдерживающимся.
- Проявление: последний успешный бэкап — 14.12.2026 15:30 (`…2026-12-14T12-02__8c1a2f76`, ~10,1 ГБ); с 14.12 16:16 — 243 FAIL подряд; локальных копий на Mac Mini и новых слепков в `/srv/metapromt/backups/contour` за этот период нет.
- Что сделано:
  - удалены 4 застрявших staging-каталога в `/tmp/contour_backup` (26 ГБ; `/tmp` снова 32 ГБ свободно);
  - внеочередной прогон: OK — `backup-metapromt-prod-prod-2026-12-24T15-21__4b5c591f`, 13 414 348 058 Б, 2307 с; промотирован в `/srv/metapromt/backups/contour`, скачан и проверен на Mac Mini (размеры, листинг архива, secrets);
  - очередной плановый прогон 19:02 (уже с обновлённым раннером): OK — `backup-metapromt-prod-prod-2026-12-24T16-02__80d63d5b`, 13 414 391 954 Б, 2237 с; staging после промоушена удалён.
- Профилактика: бэкап-раннер Mac Mini (`plegkody_infra`, `tools/backup/hourly_local_backup_py.py`, ветка `feature/home1-hourly-contour-backup`, коммит `4ae8456`) при `component_failed` / `store_promotion_failed` удаляет staging упавшего прогона на сервере сразу (`_cleanup_remote_staging`), не полагаясь на 3-часовой prune; копия на Mac Mini обновлена.
- Остаточный риск: пик staging успешного прогона ~26,5 ГБ из 32 ГБ tmpfs (`org_files.tar.gz` вырос до 12 ГБ против ~9 ГБ 14.12). При дальнейшем росте org_files tmpfs станет узким местом — стоит вынести staging с tmpfs на диск (`/`) или ограничить объём org_files.
- Ссылки: инцидент **#2054** (родитель — журнал `metapromt-prod` #1796); `server.md` §6.
