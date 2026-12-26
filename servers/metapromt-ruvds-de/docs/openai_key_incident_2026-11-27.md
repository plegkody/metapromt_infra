# Инцидент 27.11.2026 — повторная кража OpenAI-ключа (вызовы в обход LiteLLM)

**Дата разбора:** 27.11.2026
**Сервер:** `metapromt-ruvds-de` (ruvds-de, 195.133.94.48)
**Статус:** текущий ключ OpenAI скомпрометирован; доступы разработчиков временно отозваны.

## 1. TL;DR

- 23.11.2026 ключ OpenAI был убран из `.env`/`config.yaml` и оставлен только в БД LiteLLM
  (credential `metapromt_openai`, зашифрован). Тем не менее **24–26.11.2026** в кабинете OpenAI
  появились траты на модели, которых нет в LiteLLM, в первую очередь `gpt-6-astra` ($19.70).
- В `LiteLLM_SpendLogs` за ноябрь **нет вызовов `gpt-6*`** (единственные 2 строки — от 03.10.2026,
  spend = 0). Значит, **ключ используют напрямую в api.openai.com, минуя LiteLLM**. Ограничение
  списка моделей внутри LiteLLM такие вызовы не останавливает и не видит.
- Ключ расшифровывается из БД, потому что `LITELLM_SALT_KEY` не задан → солью служит
  `LITELLM_MASTER_KEY`, который лежит в `/srv/litellm/.env` (600 root) и не менялся с июня.
- Успешные SSH-входы после смены ключа: оператор (ключ `plegkody@gmail.com`), ключ
  `presentstan@gmail.com` (в т.ч. 225 входов и входы с OVH-адресов), `dgutman`
  (ключ `gluush@gmail.com`, Cherry Servers Frankfurt, 24.11.2026 06:17–09:30).
- `dgutman` был в группе `docker` и имел `sudo NOPASSWD: ALL` = фактический root.
  `presentstan` был `proxy_admin` в LiteLLM = мог читать provider-credentials.
- 27.11.2026 доступы `dgutman` (SSH-ключ, sudo, docker) и `presentstan` (SSH-ключ, nginx basic auth,
  роль proxy_admin) **временно отозваны**. Бэкапы сохранены, команды возврата — в §6.

## 2. Факты из кабинета OpenAI

| Модель | Расход |
|---|---|
| `gpt-6-astra` | $19.70 |
| `gpt-5.4` | $1.73 |
| `gpt-6-sol` | $1.46 |
| `gpt-5.4-mini` | $1.11 |
| `gpt-5.6-sol` | $1.05 |
| `gpt-6.1-terra` | $0.50 |

Итого по организации: **$100.45 из лимита $200**. Окно — 24–26.11.2026.

Сопоставление с LiteLLM (`/model/info`, 27.11.2026): в шлюзе есть только
`deepseek-v4-flash`, `gpt-5.2`, `gpt-5.4-mini`, `gpt-5.4-nano`, `gpt-5.5`,
`openrouter/google/gemini-3.5-flash`, `openrouter/z-ai/glm-5.3-flash`, `perplexity/sonar`,
`perplexity/sonar-pro`, `text-embedding-3-large`, `text-embedding-3-small`, `whisper-1`.
Моделей `gpt-6-astra` / `gpt-6-sol` / `gpt-6.1-terra` / `gpt-5.6-sol` **нет**.

`LiteLLM_SpendLogs` по дням (легитимный трафик через шлюз): 21.11 — $1.34, 22.11 — $5.05,
23.11 — $2.42, 24.11 — $1.68, 25.11 — $1.20, 26.11 — $1.19. Траты `gpt-6-astra` в этих суммах
отсутствуют → они шли мимо шлюза.

## 3. Где сейчас лежит ключ и как он «зашифрован»

- `LiteLLM_CredentialsTable` → `metapromt_openai` (единственное место, плюс, возможно, копии в
  бэкапах/дампах).
- `.env` LiteLLM: `LITELLM_MASTER_KEY`, `DATABASE_URL`, `UI_*`, `LITELLM_JWT_SECRET`, `STORE_MODEL_IN_DB`.
  Провайдерских ключей в `.env` и `config.yaml` нет (проверено). Права — `600 root`.
- `LITELLM_SALT_KEY` **не задан**. По документации LiteLLM в этом случае солью для шифрования
  credentials выступает `LITELLM_MASTER_KEY`.
  **Следствие:** любой, у кого есть дамп `litellm_db` **и** master key (или root на сервере),
  расшифровывает credential. Это не «шифрование от администратора», а защита только от утечки
  одного из двух артефактов.
- `LITELLM_MASTER_KEY` не менялся с июня 2026 (зафиксировано в аудите 18.06.2026) и один раз
  выводился в терминал (`echo $LITELLM_MASTER_KEY`, `echo "LITELLM_MASTER_KEY: '...'"` в
  `/root/.bash_history`) — если этот вывод попадал в чат/скриншот/лог, ключ мог утечь.
- В `/root` лежал старый дамп `litellm_db_backup_20260409_162700.dump` (11 МБ) с правами **644**
  (читался любым локальным пользователем). 27.11.2026 дампы перенесены в `/root/secure_backups`
  (700), файлы — 600.

## 4. Кто имел доступ (до отзыва 27.11.2026)

| Субъект | Доступ | Эффективные права |
|---|---|---|
| `plegkody@gmail.com` | root SSH-ключ; LiteLLM `proxy_admin` | полный |
| `presentstan@gmail.com` | **root SSH-ключ** в `/root/.ssh/authorized_keys`; LiteLLM `proxy_admin`; nginx basic auth `/ui` | полный root + чтение credentials через UI/API |
| `dgutman` (gluush@gmail.com) | SSH-ключ; `sudo NOPASSWD: ALL`; группа `docker` | фактический root (docker = root, sudo = root) |
| `default_user_id` | LiteLLM `proxy_admin` (системный) | полный в LiteLLM |

`docker`-группа: `docker:x:999:root,dgutman` (до отзыва).

**Идентификатор.** SSH-ключ этого пользователя исторически был подписан неверным адресом с домена
`codoproject.ru`; фактический адрес — `presentstan@gmail.com` (Игорь). 27.11.2026 комментарий ключа
на сервере и упоминания в документах исправлены на `presentstan@gmail.com`; бэкап `authorized_keys`
сохраняет исходный комментарий как историю.

**Имя хоста.** `ruvds-f1bet` — имя, выданное провайдером RUVDS (записано в `/etc/hostname` и
`/etc/hosts`), оно было таким с момента выдачи VM. `ruvds-de` / `metapromt-ruvds-de` — логическое
имя в нашем реестре и алиасах, а не hostname. Переименование hostname не делалось: оно затрагивает
почтовый стек (Exim), панель ISPmanager, сертификаты и мониторинг.

## 5. Журнал логинов (что вообще есть)

Единого журнала «доступов любым способом» нет. Есть:
- **SSH/сессии:** `journalctl -u ssh`, `/var/log/auth.log` (ротация), `last`/`lastlog` (wtmp).
- **sudo:** `journalctl _COMM=sudo` (появится только если включат auditd — сейчас есть только факты запуска sudo).
- **nginx:** `/var/log/nginx/litellm_access.log` (кто ходил в LiteLLM API/UI).
- **LiteLLM:** `LiteLLM_SpendLogs`, `LiteLLM_VerificationToken`, `LiteLLM_UserTable`.
- **auditd:** был не установлен. 27.11.2026 установлен и включён; правила на `.env`, `config.yaml`,
  `docker-compose.yml`, `/root/.ssh/authorized_keys`, `/etc/sudoers.d`, `pg_hba.conf` и на запуск
  `psql`/`docker`/`sudo` (юнит `litellm-audit-rules.service`, т.к. у `auditd.service` стоит
  `ProtectHome=true` и его `ExecStartPost` не видит `/root`).

Успешные SSH-входы с 15.11.2026 (по ключам и IP):

| Ключ | IP | Гео | Входов | Период |
|---|---|---|---|---|
| `plegkody@gmail.com` | 127.0.0.1 | локально (туннели/скрипты) | 85 | 19.11–24.11 |
| `plegkody@gmail.com` | 46.31.24.232 | Москва | 11 | 23.11–27.11 |
| `plegkody@gmail.com` | 31.148.139.54 / 176.97.135.212 | Москва / Одинцово | 3 | 19–20.11 |
| `presentstan@gmail.com` | 46.138.147.154 | MGTS, Москва | 225 | 17.11–26.11 |
| `presentstan@gmail.com` | 57.129.127.72 / 57.129.126.25 | **OVH Frankfurt (proxy/hosting)** | 17 | 20.11, 26.11 |
| `presentstan@gmail.com` | 57.131.43.200 / 146.59.12.153 | **OVH Milan / Warsaw (proxy)** | 2 | 15.11, 19.11 |
| `gluush@gmail.com` (dgutman) | 185.191.118.89 / 88.216.74.36 | **Cherry Servers, Frankfurt** | 6 | 24.11 06:17–09:30 |

Все 225 входов с 46.138.147.154 выполнены ключом `presentstan@gmail.com`; ключ оператора
(`plegkody@gmail.com`) с этого IP в выборке не встречается. То есть либо оператор пользовался
ключом с комментарием presentstan, либо этим ключом пользовался сам presentstan — это нужно
подтвердить у оператора.

Брутфорс: ~75 тыс. неуспешных попыток в журнале fail2ban sshd; успешных входов с посторонних IP,
кроме перечисленных, нет.

## 6. Что сделано 27.11.2026 (временно отозваны доступы)

Бэкапы (на сервере):
- `/root/authorized_keys.bak.20261127_043602`
- `/home/dgutman/authorized_keys.bak.20261127_043602`
- `/root/dgutman.sudoers.bak.20261127_043602`
- `/root/htpasswd_litellm.bak.20261127_043602`

Действия (полный отзыв, 27.11.2026):
1. `presentstan@gmail.com` — строка в `/root/.ssh/authorized_keys` закомментирована (`#REVOKED 2026-11-27 #`).
2. `presentstan` удалён из `/etc/nginx/.htpasswd_litellm` и `/etc/nginx/.htpasswd_codoproject` (если был);
   пользователь удалён из LiteLLM (`POST /user/delete`, HTTP 200; токенов и членств в teams — 0).
   OS-пользователя `presentstan` на сервере нет.
3. `dgutman` — ключ `gluush@gmail.com` закомментирован, затем файл `authorized_keys` убран из
   `/home/dgutman/.ssh/`; `NOPASSWD: ALL` отключён (`/etc/sudoers.d/dgutman` →
   `/root/dgutman.sudoers.disabled.20261127_043602`); удалён из групп `docker` и `sudo`;
   пароль заблокирован (`passwd -l`), login-shell заменён на `/usr/sbin/nologin`; процессов нет.
4. Ключ оператора `plegkody@gmail.com` не тронут; текущая сессия работает.

Проверка после изменений: в `/root/.ssh/authorized_keys` активен только ключ `plegkody@gmail.com`;
у `dgutman` активных ключей нет, `passwd -S` = `L`, shell `nologin`, групп кроме собственной нет;
в группе `docker` только `root`; в LiteLLM остался только `plegkody@gmail.com` (`proxy_admin`);
в nginx — только `admin` (`/ui`) и `plegkody` (`codoproject.ru`).

> **26.12.2026:** доступ `presentstan` на `ruvds-de` возобновлён в ограниченном виде (non-root SSH
> + LiteLLM v2 `proxy_admin`, root-ключ не возвращён). Детали — `docs/access_presentstan.md`.

### Как вернуть доступ (если понадобится)

```bash
# presentstan: ключ
sed -i 's|^#REVOKED 2026-11-27 # ||' /root/.ssh/authorized_keys
htpasswd /etc/nginx/.htpasswd_litellm presentstan   # и reload nginx
# LiteLLM: заново создать пользователя и выдать proxy_admin (POST /user/new)
# dgutman: ключ, shell, пароль, sudo, docker
cp /root/dgutman.authorized_keys.disabled.20261127_043602 /home/dgutman/.ssh/authorized_keys
usermod -s /bin/bash dgutman
passwd -u dgutman
usermod -aG sudo,docker dgutman
mv /root/dgutman.sudoers.disabled.20261127_043602 /etc/sudoers.d/dgutman
```

## 7. Пути, которыми ключ мог утечь (по убыванию вероятности)

1. **Человек с root/эквивалентом** (dgutman через sudo/docker; presentstan через root-ключ):
   читает `/srv/litellm/.env` → master key, затем `psql litellm_db` → расшифровывает
   `metapromt_openai`. Временная корреляция: вход `dgutman` 24.11 06:17, траты начинаются 24.11.
2. **Человек с LiteLLM `proxy_admin`** (presentstan): UI/API `/credentials` или `/model/info`
   позволяют увидеть/выгрузить provider credentials, не заходя по SSH. `/ui` был закрыт по IP,
   но API доступен по HTTPS с валидным admin-ключом.
3. **Дамп БД + master key**: старый дамп `litellm_db` (644) и `.env` (600) — если копия дампа
   уходила наружу/в бэкап, credential расшифровывается при известном master key (SALT не задан).
4. **Долгоживущий/устаревший образ LiteLLM** (`rollback-local`, 1.81.1): известно много CVE и
   постоянное сканирование 443. RCE/чтение env в контейнере = master key + DATABASE_URL.
5. **n8n**: `/n8n/` опубликован без basic auth (по аудиту), контейнер имеет доступ к своей БД;
   компрометация n8n = код-исполнение на сервере и доступ к его кредам.
6. **ISPmanager (1500)** слушает `0.0.0.0`; UFW сейчас закрывает, но при отключении UFW (как 17.08)
   панель с root-доступом окажется в интернете.
7. **Локальные артефакты**: `/tmp/pgpass`, `/tmp/pgpass2`, `/tmp/pginfo` (644, пароль БД LiteLLM),
   `/root/litellm_db_backup_*.dump` (644), `echo $LITELLM_MASTER_KEY` в истории. Любой локальный
   пользователь читает `/tmp`, а history — root.
8. **Утечка через людей/каналы**: скриншоты, чат, тикеты, репозитории, `.env` в других проектах.
   (Проверено: в `/srv`, `/root`, `/home`, `/etc` реальных `sk-proj-…` нет, кроме заглушки
   `sk-proj-........` в `.env.example`.)
9. **Прямое использование ключа после кражи** — уже наблюдается: вызовы `gpt-6-astra` идут не через
   LiteLLM, поэтому ни шлюз, ни его лимиты их не видят.

## 8. Рекомендации

### P0 — сделать немедленно

1. **Отозвать текущий ключ в OpenAI и выпустить новый.** Пока ключ жив, траты продолжаются.
   Новый ключ заводить только после закрытия путей (п. P1), иначе он утечёт так же.
2. В OpenAI: отдельный **project** под LiteLLM, **project budget + месячный лимит + алерты**
   (например, $50/мес, алерт на 50% и 80%), и по возможности ограничить модели проекта.
   Это единственная мера, которая ограничивает ущерб даже при повторной краже.
3. Оставить доступы `dgutman`/`presentstan` отозванными до выяснения; при возврате — только
   по принципу минимальных прав (без `NOPASSWD: ALL`, без `docker`, без `proxy_admin`).

### P1 — закрыть извлечение ключа (эта неделя)

4. **Задать `LITELLM_SALT_KEY`** (отдельный сильный секрет, не равный master key) и **сменить
   `LITELLM_MASTER_KEY`**. Порядок: остановить LiteLLM → выставить оба в `.env` (600) → пересоздать
   контейнер → заново ввести ВСЕ credentials (DeepSeek, Perplexity, OpenAI) — при смене соли старые
   значения перестанут расшифровываться. Все виртуальные ключи при смене master key нужно
   перевыпустить/обновить у потребителей (платформа, n8n) — планировать окно.
5. **Убрать `dgutman` из `docker`** (уже сделано) и **никогда не давать `docker` разработчикам**:
   членство в группе `docker` = root.
6. **Удалить/переместить локальные копии секретов**: `/tmp/pgpass*`, `/tmp/pginfo`; дампы
   `litellm_db` — в каталог `700` и только там, где нужно. Права на дампы — `600`.
7. **Включить auditd** на `/srv/litellm/.env`, `/srv/litellm/config.yaml`, `/srv/litellm/docker-compose.yml`,
   `/var/lib/postgresql`, а также правила на `execve` для `sudo`/`sshd`/`psql`/`docker`.
   Это даст журнал «кто читал секреты и что запускал» — сейчас его нет.
8. **Ограничить SSH по источникам** (`AllowUsers root@<IP оператора>`, либо `Match Address`),
   включить `AuthenticationMethods publickey`, убрать root-ключи, кроме личного ключа оператора.
9. **Проверить n8n**: закрыть `/n8n/` basic auth или IP-allowlist, обновить образ, проверить,
   что в credentials n8n нет ключей провайдеров.
10. **Закрыть ISPmanager 1500** (UFW deny/allow from operator IP) и закрепить «один файрвол — UFW»
    (boot-hook ISPmanager уже отключён; следить health-check'ом).

### P2 — устойчивость и наблюдаемость

11. **Сверка расходов OpenAI ↔ LiteLLM**: ежедневный скрипт сравнивает spend OpenAI (Usage API)
    с `LiteLLM_SpendLogs`; расхождение = вызовы мимо шлюза → алерт. Это ловит повтор кражи в день,
    а не через неделю.
12. **Алерты OpenAI** на аномалии по моделям, которых нет в LiteLLM (например, `gpt-6-*`).
13. **Обновить образ LiteLLM** `rollback-local` → актуальный stable (задача #136), затем регулярно.
14. **Бюджеты виртуальных ключей**: у 112 ключей `max_budget = NULL`; проставить лимиты и сузить
    набор моделей (это не спасёт от прямого использования OpenAI-ключа, но ограничит злоупотребление
    самим LiteLLM).
15. **Убрать `network_mode: host`** у LiteLLM (пробросить только `127.0.0.1:4000`) — уменьшает
    поверхность и упрощает изоляцию.
16. **WireGuard/VPN** для админ-доступа вместо открытого 22/1500.
17. Ротация ключей провайдеров по расписанию и хранение в одном месте (Vault/аналоги), без копий
    в `/tmp`, истории и репозиториях.

## 9. Проверки

```bash
# 1) Провайдерских ключей нет в файлах LiteLLM (только имена переменных)
cut -d= -f1 /srv/litellm/.env
grep -nE 'api_key' /srv/litellm/config.yaml   # ожидаем пусто

# 2) В LiteLLM-логах нет gpt-6 (значит вызовы мимо шлюза)
sudo -u postgres psql -d litellm_db -tAc \
 "select \"startTime\", model, spend from \"LiteLLM_SpendLogs\" where model ilike 'gpt-6%' or model ilike '%astra%';"

# 3) Кто мог читать .env (после auditd)
ausearch -k litellm_env -ts today | tail -50

# 4) Успешные SSH-входы
journalctl -u ssh --since today | grep Accepted

# 5) Права на секреты
find /srv /root /tmp -maxdepth 3 \( -name '.env*' -o -name '*pgpass*' -o -name '*.dump' \) \
  -printf '%m %u:%g %p\n'
```

## 10. Открытые вопросы

- Подтвердить у оператора, кому принадлежит ключ `presentstan@gmail.com` (225 входов с московского
  MGTS-IP и входы с OVH-прокси).
- Нужен ли `dgutman`/`presentstan` доступ в принципе и в каком объёме (только деплой? только чтение?).
- Кто и когда получит новый ключ OpenAI и в каком проекте он будет заведён.

## 11. Дополнительно выполнено 27.11.2026 (P1)

- **auditd** установлен, включён в автозапуск; правила применены юнитом `litellm-audit-rules.service`
  (9 правил: чтение `.env`/`config.yaml`, `authorized_keys`, `sudoers.d`, `pg_hba.conf`, запуск
  `psql`/`docker`/`sudo`). Проверено: чтение `.env` и запуск `sudo` попадают в `audit.log`.
- **Копии секретов убраны:** удалены `/tmp/pgpass`, `/tmp/pgpass2`, `/tmp/pginfo` и `/tmp/pgpass.py`;
  дампы `litellm_db` перенесены в `/root/secure_backups` (700), файлы 600.
- **Права:** `config.yaml` → 640; `/srv/n8n/.env` → 600.
- **UFW:** `deny 1500/tcp` (v4+v6); правило `allow 5678/tcp` удалено.
- **n8n:** остановлен, `restart="no"` в `/srv/n8n/docker-compose.yml` (бэкап в `/root`), порт 5678
  не слушается; код и данные остались.
- **Идентификатор:** исправлен SSH-ключ presentstan — ошибочный адрес с домена codoproject.ru заменён
  на `presentstan@gmail.com` в `/root/.ssh/authorized_keys` и в документах.
- **Те же доступы отозваны на `metapromt-prod`** (27.11.2026): `dgutman` и `presentstan` удалены из
  групп `docker`, `adm`, `systemd-journal`, `metapromt-dev`, ключи в `/home/*/.ssh/authorized_keys`
  закомментированы, пароли заблокированы, shell → `nologin`, активная сессия `dgutman` завершена.
  Root-ключа `presentstan` на prod не было. Детали — `servers/metapromt-smartape-1/{server.md,docs/action_log.md}`.
- **28.11.2026 ~16:29 доступы на `metapromt-prod` восстановлены** по запросу оператора: ключи из
  бэкапов `/root/*.authorized_keys.bak.20261127_082311`, shell `/bin/bash`, группы
  `docker,adm,systemd-journal,metapromt-dev`; комментарий ключа presentstan исправлен на
  `presentstan@gmail.com`. На `ruvds-de` доступ остаётся отозванным. Пароли остаются заблокированы —
  вход по SSH-ключу.
- **Пароль PostgreSQL `plegkody` сменён** (P1.2a): обновлены все 7 env-файлов (LiteLLM, codoai, n8n)
  и `/root/.pgpass`; LiteLLM пересоздан, liveliness 200, старый пароль отклоняется. Новый хранится в
  `/root/secure_backups/pg_plegkody_20261127.txt` (600). Попутно выяснилось, что в `/srv/litellm/.env`
  лежал устаревший неверный пароль, а контейнер работал со старым из `.pgpass`; теперь значения унифицированы.
- **Ключ OpenAI заменён** (27.11.2026): старый отозван оператором, новый записан в credential
  `metapromt_openai`, контейнер пересоздан. Проверено: прямой `api.openai.com/v1/models` → 200,
  через LiteLLM `v1/embeddings` → 200. Значение ключа нигде не логировалось и не попадало в чат;
  временный файл на сервере и локальная копия удалены. Урок: после PATCH credential нужен рестарт
  контейнера — LiteLLM кэширует старый ключ и иначе отдаёт 401 `token_invalidated`.

## 12. Хронология действий 27–28.11.2026 (MSK)

| Время | Что сделано |
|---|---|
| 27.11 07:36–07:52 | `ruvds-de`: полностью отозваны доступы `dgutman` (ключ, sudo, docker, sudo-группа, пароль, shell `nologin`) и `presentstan` (root-ключ, nginx basic auth, пользователь удалён из LiteLLM). Бэкапы в `/root/*.bak.20261127_043602`. |
| 27.11 07:51 | Починен SSH-канал `metapromt-ruvds-de`: `127.0.0.4` недостижим локально (AdGuard WFP) → `127.0.0.1:22023`, туннель через `ruvds-de-direct`; `ssh ruvds-de` работает. |
| 27.11 08:15–08:25 | `metapromt-prod`: отозваны доступы `dgutman` и `presentstan` (ключи, группы `docker/adm/systemd-journal/metapromt-dev`, пароли, shell `nologin`, активная сессия завершена). Бэкапы `/root/*.bak.20261127_082311`. |
| 27.11 08:20 | P1: установлен/включён `auditd` (9 правил, отдельный юнит `litellm-audit-rules.service`); удалены `/tmp/pgpass*`, `/tmp/pginfo`, `/tmp/pgpass.py`; дампы `litellm_db` → `/root/secure_backups` (600); `config.yaml` 640, `n8n/.env` 600; `ufw deny 1500/tcp`; n8n остановлен, `restart="no"`, UFW 5678 удалён; исправлен идентификатор presentstan. |
| 27.11 08:35 | P1.2a: сменён пароль PostgreSQL `plegkody`; обновлены 7 env-файлов и `/root/.pgpass`; LiteLLM пересоздан; старый пароль отклоняется. Новый — `/root/secure_backups/pg_plegkody_20261127.txt` (600). |
| 27.11 08:45–08:52 | P0 (ключ): старый ключ OpenAI отозван оператором; новый записан в credential `metapromt_openai` (`PATCH` + пересоздание контейнера); проверено `v1/embeddings` → 200; значение не логировалось; временный и локальный файлы удалены. |
| 27.11 09:20–09:25 | Проверка доступности прода: 200 с трёх точек, 0 ответов 5xx; зафиксирован один кратковременный TLS-стол ~19 с с этой машины (после — 3/3 быстро). |
| 28.11 16:29 | По запросу оператора доступы `dgutman` и `presentstan` **восстановлены только на `metapromt-prod`** (ключи, shell, группы). На `ruvds-de` остаются отозванными. |
