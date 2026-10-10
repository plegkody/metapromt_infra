# Карточка сервера — smartape-1 (metapromt.ru)

> Единый источник правды об этом сервере. **Перед любой операцией на сервере читай этот файл.**
> После любого изменения на сервере — дополняй секцию «Журнал изменений» (дата/время, кто сделал,
> под каким пользователем, что именно изменилось и что показали команды).
>
> Реквизиты доступа: `secrets/smartape-1.env` (git-ignored); подключение — `ssh smartape-1 "..."`
> (ключ `plegkody2`) или `python tools/ssh.py smartape-1 "..."` (пароль из env).
>
> Передача контекста для продолжения работ в другой сессии — `servers/smartape-1/HANDOFF.md`.

## 1. Общая информация

| Параметр | Значение |
|---|---|
| Алиас в репозитории | `smartape-1` |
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
| Пароль по SSH (root) | пароль в `secrets/smartape-1.env` (`SSH_PASSWORD`) — подключаться только через `python tools/ssh.py smartape-1 ...`; **включён** (отключить только по явному указанию после проверки ключевого доступа) |
| Пользователи | `plegkody` (uid 1000, в группе `sudo`, NOPASSWD), `root` |
| Панель VMmanager | `VM_URL` / `VM_LOGIN` / `VM_PASSWORD` в `secrets/smartape-1.env` |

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
- Развёртывание — по runbook: `servers/smartape-1/docs/full_bootstrap_runbook.md`
  (адаптирован из `metapromt.com`).
- План контуров и портов (prod + test, изоляция портов): `servers/smartape-1/docs/contours_and_ports.md`.

## 5. Ограничения / риски

- Новый рабочий сервер — после настройки доступ на запись должен быть ограничен.
- Парольный SSH пока включён (осознанно, до завершения настройки ключевого доступа).
- Публичные проверки nginx/certbot невозможны до появления DNS-записей `metapromt.ru`.
- Дополнительный IP (94.198.52.193) присутствует, назначение не подтверждено.

## 6. Журнал изменений

| Дата/время (MSK) | Кто | Пользователь | Что изменилось |
|---|---|---|---|
| 10.10.2026 ~14:30 | агент | локально (репо) | Заведён сервер `smartape-1` в структуре репозитория: созданы `servers/smartape-1/server.md` и `servers/smartape-1/env.example`; при отсутствии реального пароля файл `secrets/smartape-1.env` создан из шаблона. |
| 10.10.2026 ~15:10 | агент | root (пароль) | Настроен ключевой SSH-доступ: публичный ключ `plegkody2` добавлен в `/root/.ssh/authorized_keys`; создан пользователь `plegkody` (ключ в `/home/plegkody/.ssh/authorized_keys`, группа `sudo`, `/etc/sudoers.d/plegkody` NOPASSWD); парольная аутентификация оставлена включённой. Проверено: `ssh smartape-1` → `plegkody`, `sudo -n` работает; `ssh root@91.219.151.244` → `root`. |
| 10.10.2026 ~15:15 | агент | plegkody | Инвентаризация: Ubuntu 26.04 LTS (kernel 7.0.0-22-generic), 12 vCPU / 62 GiB RAM / 500 GB (`/` занято 2.9 GB), swap нет; слушает только `sshd :22`. Приложения не установлены. |
| 10.10.2026 ~15:20 | агент | локально (репо) | Создан глобальный навык `metapromt-smartape-1` (`~/.cursor/skills/metapromt-smartape-1/SKILL.md`). В проект перенесён и адаптирован runbook → `servers/smartape-1/docs/full_bootstrap_runbook.md`. Заведены локальные задачи (platform-tasks): bootstrap metapromt.ru, SSH-доступ, перенос runbook, DNS-записи. |
| 10.10.2026 ~15:40 | агент | локально (репо) | Уточнение требований оператора: поднимаем **два контура** (prod и test) с порталом, Langfuse и n8n в каждом, с изоляцией портов. Добавлен план `servers/smartape-1/docs/contours_and_ports.md`. DNS-план расширен (prod + test + n8n); apex `metapromt.ru` не трогаем (там сайт CS-Cart на другом хостинге). Обновлены локальные задачи (родитель, DNS, новая подзадача n8n/test-контур). |
| 10.10.2026 ~16:00 | оператор | панель reg.ru | Оператор завёл DNS-записи (зона `metapromt.ru` на `ns1.reg.ru`/`ns2.reg.ru`). Прод-записи и `portal.test` работают: `portal.metapromt.ru`, `langfuse.metapromt.ru`, `n8n.metapromt.ru`, `portal.test.metapromt.ru` → 91.219.151.244 ✓. При этом `langfuse.test.metapromt.ru` и `n8n.test.metapromt.ru` отдают **NXDOMAIN на авторитативных NS**, хотя в панели отображаются — им требуется повторно сохраниться/примениться. Apex `@` и `www` по-прежнему → 185.179.190.68 (сайт CS-Cart, не трогаем). |
| 10.10.2026 ~16:20 | оператор | панель reg.ru | Оператор удалил и заново добавил `A langfuse.test` и `A n8n.test`. Перепроверка: **все 6 записей** резолвятся → 91.219.151.244 (авторитативные NS `ns1.reg.ru`/`ns2.reg.ru` и публичные 1.1.1.1/8.8.8.8/9.9.9.9): portal, langfuse, n8n, portal.test, langfuse.test, n8n.test. DNS-этап закрыт. |
