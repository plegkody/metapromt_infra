---
name: metapromt-smartape-1
description: Manage the MetaPromt production server (logical key `metapromt-prod` in the global registry `servers.yaml`; SmartApe VPS, host alias `smartape-1`, user plegkody, key plegkody2) — SSH access, bootstrap per runbook, service management, diagnostics. Use when the user asks to connect to or operate on the production server / the SmartApe server / smartape-1, or to (re)provision its stack (nginx, Docker, Postgres+AGE, Langfuse, FastAPI backend, React UI). Authoritative content lives in the metapromt_infra repo (D:\DEV\metapromt_infra\servers\metapromt-smartape-1\). The former production server (key `metapromt-old-prod`) is now the test server and is currently unreachable.
compatibility: opencode
---

# metapromt-smartape-1 — production server (key `metapromt-prod`, SmartApe)

> **Canonical location:** `D:\DEV\metapromt_infra\servers\metapromt-smartape-1\`
> (server card `server.md`, this skill, scripts). Authoritative here; loaded directly via `skills.paths`.
>
> **Single source of truth for the address** is `C:\Users\plegk\.config\opencode\servers.yaml`
> (key `metapromt-prod`). The `{{metapromt-prod.*}}` tokens below resolve there. Never hardcode a domain here.

## Server Info

| Параметр | Значение |
|---|---|
| **Registry key** | `prod` (see `servers.yaml`) |
| **Hostname** | `{{metapromt-prod.host}}` |
| **IP** | `{{metapromt-prod.ip}}` (основной) + `94.198.52.193` (доп.) |
| **Провайдер** | SmartApe — VM `metapromt-smartape-1` (id 95173), панель https://vps.smartape.net |
| **OS** | Ubuntu 26.04 LTS (kernel 7.0.0-22-generic) |
| **Ресурсы** | 12 vCPU / 62 GiB RAM / 500 GB NVMe (KVM), swap 0 |
| **User** | `plegkody` (в группе `sudo`, NOPASSWD) |
| **SSH key** | `~/.ssh/plegkody2` |
| **SSH host alias** | `{{metapromt-prod.ssh_alias}}` |
| **Relation to old prod** | former prod (key `old_prod`) → теперь ТЕСТОВЫЙ сервер; сейчас недоступен из-за аварии у оператора |

## SSH Config (в `~/.ssh/config`)

```
Host smartape-1
    HostName {{metapromt-prod.ip}}
    User plegkody
    Port 22
    IdentityFile ~/.ssh/plegkody2
    IdentitiesOnly yes
    AddKeysToAgent yes
    ForwardAgent yes
    ServerAliveInterval 60
    ServerAliveCountMax 3
    StrictHostKeyChecking accept-new
```

## Подключение

> **По умолчанию — через SSH-канал (обязательно).** Чтобы не устраивать «шторм»
> подключений (сервер отвечает блокировками UFW/fail2ban/MaxStartups на частые
> новые SSH — задачи #112/#113), все команды идут через **один** постоянный канал.
> Перед любой работой с сервером поднимите канал и используйте его имя
> `metapromt-prod` (логический ключ реестра), а не прямой алиас:
>
> ```powershell
> $CH = "C:\Users\plegk\.config\opencode\skill\ssh-channel\channel.py"
> python $CH ensure metapromt-prod     # идемпотентно: поднят => no-op
> ssh metapromt-prod "whoami; hostname"
> ```
>
> Канал также публикует сервисные порты локально под тем же именем:
> `metapromt-prod:15455` → Postgres prod (`5455`), `metapromt-prod:18000` → API prod
> (`8000`). Прямой алиас `smartape-1` остаётся fallback (крайний случай).
> Подробности и поля конфигурации (`servers.yaml` → `channel:`) — навык `ssh-channel`.

```powershell
# Каналом (предпочтительно):
ssh metapromt-prod "whoami; hostname"

# Прямой алиас (fallback, только если канал поднять нельзя):
ssh smartape-1 "whoami; hostname"

# Интерактивная сессия
ssh metapromt-prod

# Вход root по тому же ключу также включён
ssh root@{{metapromt-prod.ip}} "whoami"

# Через инструмент репозитория metapromt_infra (пароль из secrets/smartape-1.env)
python tools/ssh.py smartape-1 "uptime"
```

Все приложения должны слушать **только `127.0.0.1`**; наружу публикуется только nginx (`:80/:443`).
Секреты — только в `.env` на сервере (не в git).

## Текущий статус (обновлено 10.10.2026)

- Сервер **развёрнут**: nginx+certbot, Docker Engine, PostgreSQL+Apache AGE, Langfuse v3, FastAPI-бэкенд, React-UI, n8n.
- **Два изолированных контура** (разные контейнеры/сети/порты): **prod** (`{{metapromt-prod.portal}}`, `{{metapromt-prod.langfuse}}`, `{{metapromt-prod.n8n}}`; key `metapromt-prod`) и **test** (`{{metapromt-smartape-1-test.portal}}`, `{{metapromt-smartape-1-test.langfuse}}`, `{{metapromt-smartape-1-test.n8n}}`; key `metapromt-smartape-1-test`).
- Стек поднят полностью; статус прохождения — таблица в runbook (все prod+test `[x]`).
- План портов/контуров — `servers/metapromt-smartape-1/docs/contours_and_ports.md` (репо `metapromt_infra`).
- Парольный SSH-доступ **оставлен включённым** (ключевой настроен; отключать — только по явному указанию).
- **Файрвол UFW включён** (10.10.2026): `default deny incoming` / `allow outgoing`, `IPV6=yes`, `DEFAULT_FORWARD_POLICY=ACCEPT`; входящие `22/tcp` (rate-limit), `80/tcp`, `443/tcp`; автозапуск (`systemctl enable ufw`). Установлен **`fail2ban`** (jail `sshd`). sshd и nginx переведены на **IPv4-only** (`ssh.socket` без `[::]`, `sshd AddressFamily inet`, из nginx убран `listen [::]:80`). Скрипт применения — `scripts/firewall_setup.sh`; политика/обоснование/трекер — `docs/security.md`; ожидаемая политика — `servers.yaml` (`firewall:`).
- **Разработчики** (10.10.2026, уровень «Разработчик», политика — `docs/team_access_policy.md`): пользователи `dgutman`, `presentstan` (ключи с `trendkey`), группа `metapromt-dev`; ACL на код/UI/env; ограниченный sudo (restart `metapromt-api`/`-test`, `reload nginx`, read-only docker); группы `systemd-journal`/`adm`; `psql`. Полный админ и создание пользователей — только `plegkody`.
- Открытые пункты: `LITELLM_VIRTUAL_KEY` (обновляется через env-патч — см. раздел ниже); `psycopg[binary]` добавлен в `be/requirements.txt` platform-репозитория.

## Структура на сервере

- Код: `/srv/metapromt/repos/metapromt_platform/` (один checkout; контур выбирается `.env`/`.env.test` и systemd-юнитами).
- Контуры: `/srv/metapromt/{prod,test}/{postgres,langfuse,n8n}/`.
- Хранилище: `/srv/metapromt/storage/` (org-файлы), `/srv/metapromt/platform_data/` (crawl4ai, playwright), `/srv/metapromt/env_patches/` (env-патчи).
- systemd: `metapromt-api` (prod, `127.0.0.1:8000`), `metapromt-api-test` (test, `127.0.0.1:8001`); `nginx` — edge (`:80/:443`).
- Публично слушают только `:22/:80/:443`; все остальные сервисы — `127.0.0.1`.

## Работа с .env-файлами сервера (секреты без утечки в чат)

Применимо к **любым** секретам (LLM-ключи, токены интеграций и т.п.) и к любому серверу (выбирается по SSH-alias).

**Железный инвариант:** агент **никогда** не читает и не печатает ЗНАЧЕНИЯ переменных
(никаких `Read`/`cat`/`type`/`Get-Content` env-файлов). Допустимо узнавать только **список имён**
переменных — специальными скриптами.

Инструмент на сервере: `/usr/local/bin/env_file_tool` (исходник `env_file_tool.sh` рядом с навыком):
- `env_file_tool keys <file>` — печатает только ИМЕНА переменных (значения не выводятся);
- `env_file_tool patch <patch_file> <target> [...]` — переносит ТОЛЬКО ключи из патча (точечно);
- `env_file_tool replace <source_file> <target> [...]` — заменяет целевой файл ЦЕЛИКОМ.
- Любая мутация: бэкап `<target>.bak.<ts>`, сохраняются владелец/права, CRLF срезается.
- `RESTART_SERVICES="svc1 svc2"` — перезапустить сервисы после patch/replace.

### Сценарий A — синхронизация файла целиком (pull → правка локально → push)

Клиентские обёртки лежат рядом с этим навыком (`env-fetch.ps1`, `env-push.ps1`, `env-keys.ps1`):

1. **Скачать текущий env локально** (значения не печатаются, показываются только имена):
   ```powershell
   & "<skill>\env-fetch.ps1" -Alias <host> -Remote <remote.env> -Local <local file>
   ```
2. Оператор правит локальный файл.
3. **Залить обратно целиком** (по умолчанию `-Mode replace`; `-Mode patch` — только ключи из файла):
   ```powershell
   & "<skill>\env-push.ps1" -Alias <host> -Local <local file> -Remote <remote.env> -Restart "metapromt-api metapromt-api-test"
   ```

### Сценарий B — точечный патч на сервере (напр. LiteLLM-ключ)

1. Файл-патч: `/srv/metapromt/env_patches/pending.env` (имена + `CHANGE_ME`).
2. Оператор сам вписывает значения.
3. Агент применяет:
   ```bash
   RESTART_SERVICES="metapromt-api metapromt-api-test" env_file_tool patch \
     /srv/metapromt/env_patches/pending.env \
     /srv/metapromt/repos/metapromt_platform/be/.env \
     /srv/metapromt/repos/metapromt_platform/be/.env.test
   ```

Проверить имена без значений: `env_file_tool keys <file>` (на сервере) или `env-keys.ps1 -Path <local>`.

**Правила безопасности и формат (обязательно):**
- Env-файлы **никогда** не должны попадать в репозиторий: храните их в git-ignored каталоге
  (напр. `secrets/`; маски `secrets/` и `*.env` уже в `.gitignore`). Перед сохранением проверяйте
  `git check-ignore -v <path>`.
- **Переносы строк:** правка на Windows добавляет CRLF, а сервер — Unix. При заливке переносы
  нормализуются в LF: `env-push.ps1` делает это на клиенте, `env_file_tool replace` дополнительно
  срезает `\r` на сервере, `patch` игнорирует `\r` в значениях.
- **По умолчанию локальный файл удаляется после успешной заливки** (`env-push.ps1`); чтобы
  сохранить — передайте `-KeepLocal`.

## Диагностика

```powershell
ssh smartape-1 "hostname; uname -a; uptime; free -h; df -h /"
ssh smartape-1 "ss -tlnp"                      # какие порты слушают
ssh smartape-1 "sudo ufw status verbose; systemctl is-enabled ufw; sudo fail2ban-client status sshd"   # файрвол/баны
ssh smartape-1 "sudo systemctl status nginx --no-pager"
ssh smartape-1 "sudo docker ps"
```

### Диагностика «мигающего» SSH-подключения (то проходит, то таймаут)

Вывод 10.10.2026: сначала проверять **серверную** сторону, а не клиента. Рецепт:

```bash
ssh smartape-1 "sudo ufw status verbose; command -v fail2ban-client && systemctl is-active fail2ban; sudo iptables -L -n | head; sudo nft list tables; sudo ss -tlnp | grep :22; sudo sshd -T | grep -Ei 'allowusers|permitrootlogin|passwordauthentication|maxstartups'"
```

- На `smartape-1` (10.10.2026): `ufw`/`fail2ban` отсутствуют, `iptables`/`nft` INPUT без правил
  блокировки, `:22` без source-IP ограничений → сервер ничего не фильтрует.
- **Внешняя проверка** (исключить whitelist провайдера) — с другого сервера, напр. Germany:
  `ssh -o RemoteCommand=none ruvds-de "timeout 8 bash -c 'echo > /dev/tcp/91.219.151.244/22' && echo OPEN || echo BLOCKED"`
  (`-o RemoteCommand=none` обязателен: у алиаса `ruvds-de` в `~/.ssh/config` задан `RemoteCommand`,
  который конфликтует с командой в строке вызова).
- Если TCP/22 открыт извне и на сервере нет фильтров, а сбои «мигают» — причина на стороне
  клиента (интернет/VPN/прокси Hiddify), а не сервера. Подробно — `docs/ssh_connectivity_incident_2026-10-10.md`.
- **Обход при «мигании» (проверено 11.10.2026):** если прямой `ssh smartape-1` таймаутит, а с
  внешней точки порт открыт — идти через немецкий сервер как jump-host:
  `ssh -o ProxyJump=ruvds-de -o BatchMode=yes smartape-1 "<cmd>"`. Причём серия быстрых SSH с
  доверенной машины сама провоцирует временную потерю `:22` (класс задачи #112) — делать паузы.
  Инструменты, зовущие `ssh <host>` напрямую (в т.ч. `platform_tasks.py`), ProxyJump сами не
  подставляют, НО `platform_tasks.py` читает env `PLATFORM_TASKS_SSH_OPTS` — его можно направить
  через jump-host: `$env:PLATFORM_TASKS_SSH_OPTS="-o ProxyJump=ruvds-de"` (проверено 11.10.2026,
  работает и для чтения, и для записи). Если jump-host тоже недоступен — работать в локальном блокноте.
- **Многошаговая диагностика (проверено 11.10.2026):** команды со сложным экранированием (`$`,
  кавычки, `awk`) НЕ собирать в одну строку — писать bash-скрипт локально и слать через stdin:
  `(Get-Content -Raw s.sh) -replace "`r","" | ssh -o ProxyJump=ruvds-de smartape-1 "bash -s"`.
  Иначе PowerShell подставит `$(...)` локально, а CRLF сломает строки на сервере
  (`$'\r': command not found`).
- **Запись файла на сервер из PowerShell 5.1 — только через base64 (урок 11.10.2026).**
  При вызове нативной программы (`ssh`) PowerShell **срезает внутренние двойные кавычки** в
  аргументах. Поэтому `ssh host 'echo -e "[Service]\nLimitNOFILE=65536\n" | sudo tee f'`
  молча пишет в файл мусор (`[Service]nLimitNOFILE=65536n` — `\n` и кавычки потеряны), а
  `ssh host "grep \"Max open files\" f"` превращается в `grep Max open files f` и падает
  (`grep: open: No such file`). Надёжный способ записать точный контент:
  локально посчитать `[Convert]::ToBase64String([Text.Encoding]::ASCII.GetBytes($content))`,
  затем `ssh host 'echo <BASE64> | base64 -d | sudo tee <path>'` — кавычки/`\n`/`$` не проблема.
  Для read-only проверок избегать внутренних `"` — писать шаблон без пробелов (`grep -i max.open`),
  либо вынести в скрипт через stdin (см. пункт выше). Всегда перечитывать записанный файл (`cat`).


### Диагностика «портал не отображается» / массовые 500 (уроки 11.10.2026)

1. **Сначала — что именно не грузится.** Открыть портал браузером (Playwright) и снять network:
   «пустой экран» обычно = не догрузился крупный JS-чанк роутера (`/assets/router-*.js`, ~4.6 МБ) —
   без него React не монтируется. Мелкие ассеты грузятся, а большой висит → копать доставку/дескрипторы.
2. **Разделить «сервер» и «путь».** На сервере `curl -sk https://127.0.0.1/assets/<file>` отдаётся
   мгновенно (сотни МБ/с), а снаружи медленно → дело в сетевом пути (клиент/VPN), не в сервере.
   Внешняя контрольная точка — с `ruvds-de`.
3. **Счётчик дескрипторов — только под `sudo`.** `ls /proc/$(systemctl show metapromt-api -p MainPID --value)/fd | wc -l`
   без `sudo` даёт `0` (чужой процесс). Сравнить с `Max open files` из `/proc/<pid>/limits`.
4. **Пустой `psycopg2.OperationalError` при коннекте к БД = клиентское исчерпание дескрипторов**
   (сокет не создаётся → Postgres ничего не логирует). Симптом: 500 на всех эндпоинтах,
   `/health` = 200 (не трогает БД). Класс инцидента **#115**.
5. **`systemctl restart` может закончиться SIGKILL.** `State 'stop-sigterm' timed out. Killing.` →
   `Failed with result 'timeout'` — процесс не успевает остановиться за 90 с. Задача **#160**.
6. **Текущий режим backend — COMBINED** (нет `split.conf`, нет `metapromt-worker`); проверить —
   `scripts/worker_split.sh status`. Пул соединений включается отдельной переменной
   `POSTGRES_USE_CONNECTION_POOL` (с 11.10.2026 — **обязательна ON** независимо от split; задача **#161**).

## Примечания

- Стек ещё не установлен — команды управления сервисами (nginx/docker/systemd) заработают после
  прохождения runbook.
- Пользователь `plegkody` создан 10.10.2026; `root` по паролю тоже доступен до отключения парольной
  аутентификации.
- Репозиторий инфраструктуры: `D:\DEV\metapromt_infra` (server card: `servers/metapromt-smartape-1/server.md`).
