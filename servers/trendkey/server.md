# Карточка сервера — trendkey-server

> Единый источник правды об этом сервере. **Перед любой операцией на сервере читай этот файл.**
> После любого изменения на сервере — дополняй секцию «Журнал изменений» (дата/время, кто сделал,
> под каким пользователем, что именно изменилось и что показали команды).

## 1. Общая информация

| Параметр | Значение |
|---|---|
| Название | trendkey-server |
| IP-адрес | 185.179.190.68 |
| Hostname | v742201 |
| ОС | Debian GNU/Linux 10 (buster), ядро 4.19.0-20-amd64 |
| Панель управления | ISPmanager (mgr5) — https://185.179.190.68:1500 |
| Ресурсы | 4 vCPU / 3.9 GiB RAM / диск 59G (занято 32G), swap 0B |
| Временная зона | MSK (UTC+3) |

## 2. Доступ

| Способ | Реквизиты |
|---|---|
| root по SSH | пароль в локальном `secrets/trendkey.env` (`SSH_PASSWORD`) — подключаться только через `python tools/ssh.py trendkey ...`, пароль в чат не выводить |
| Ключевой вход | `plegkody`, `dgutman`, `presentstan` — ключи скопированы с metapromt.com (созданы 01.10.2026) |
| Панель ISPmanager | `ISP_LOGIN` / `ISP_PASSWORD` в локальном `.env` |
| sudo | **не установлен** на сервере |

## 3. Программное обеспечение

| Компонент | Значение |
|---|---|
| Веб-сервер front | nginx 1.20.2 — порты 80, 443 (публичный IP); HTTP/2 включён на всех HTTPS-vhost'ах (03.11.2026, см. `docs/nginx-http2.md`) |
| Веб-сервер backend | Apache 2 — 127.0.0.1:8080 |
| PHP | CLI 7.3.31; PHP-FPM 7.3, 7.4 + ISP-версии 5.6 / 7.1 / 7.4 / 8.0 |
| СУБД | MariaDB 10.3.34 |
| Почта | exim4 (отправка) + Dovecot (IMAP/POP3) |
| DNS | bind9 |
| Защита | ispmanager-ddos |
| Панель | ISPmanager (ihttpd, порт 1500, каталог `/usr/local/mgr5`) |

## 4. Хостинг-аккаунт и сайты

- Хостинг-пользователь ISPmanager: **`dezruser`** (uid/gid 1010), home `/var/www/dezruser/data`.
- Группа `mgrsecure` (gid 1000) — включает `dezruser`.
- Корень сайтов: `/var/www/dezruser/data/www/<домен>/`

| Домен | Путь | Содержимое / CMS |
|---|---|---|
| metapromt.ru | `.../metapromt.ru/` | CS-Cart v4.20.1 (интернет-магазин) |
| dezr.ru | `.../dezr.ru/public_html/` | основной сайт |
| internal.dezr.ru | `.../internal.dezr.ru/` | внутренний сервис |
| partners.septolit.ru | `.../partners.septolit.ru/public_html/` | партнёрский сайт |
| opt.septolit.ru | `.../opt.septolit.ru/public_html/` | оптовый сайт |
| iachallenge.ru | `.../iachallenge.ru/` | demo-lms + index.html |
| test.metapromt.ru | `.../test.metapromt.ru/` | тестовый |
| dezr.ru_copy | `.../dezr.ru_copy/` | копия dezr.ru |

- Бэкапы ISPmanager: `/var/www/dezruser/data/mp-backups/` (каталоги вида `20260921-121351`).

## 5. Права доступа (важно)

- Файлы сайтов принадлежат владельцу `dezruser`; каталоги в основном `755`, файлы `644`.
- Группа **`webdev`** (gid 1014) — в неё входят `plegkody`, `dgutman`, `presentstan`.
- **Права на запись через группу `webdev` выданы только на 3 сайта** (`chgrp webdev` + group-write + setgid):
  - `metapromt.ru`
  - `test.metapromt.ru`
  - `iachallenge.ru`
- По этим трём сайтам наши пользователи могут **читать и редактировать** файлы (без sudo и без root).
- **Новые файлы автоматически доступны группе** за счёт default ACL `g:webdev:rwx` (`setfacl -d`): создаются сразу с группой `webdev` и правами на запись (проверено — работает даже при `umask 022`). Пакет `acl` установлен вручную (setfacl/getfacl 2.2.53).
- По остальным сайтам (`dezr.ru`, `internal.dezr.ru`, `*.septolit.ru`, `dezr.ru_copy`) — только **чтение**.
- Чтобы менять остальные сайты:
  1. войти как root (`su -`, пароль root в `secrets/trendkey.env`) — полный доступ;
  2. войти как `dezruser` (нет ключей/пароля у нас);
  3. через файловый менеджер панели ISPmanager.

## 6. Ограничения / риски

- **Debian 10 buster — EOL**: репозитории `security.debian.org` отдают 404, обычное обновление
  пакетов сломано (нужно переводить на `archive.debian.org`).
- **sudo не установлен** (установка упирается в EOL-репозитории).
- Нет swap.
- **Модуль панели `lib/web.so` не загружается** (`undefined symbol: _ZTIN7isp_api17HappyFilterActionE`) — часть веб-настроек ISPmanager (форма `websettings`, в т.ч. переключатель HTTP/2) недоступна; настройки веб-сервера менять через конфиги nginx/скрипты, не через панель.
- Сервер рабочий/продакшн — **радикально менять его механизмы нельзя**.

## 7. Журнал изменений

| Дата/время (MSK) | Кто | Пользователь | Что изменилось |
|---|---|---|---|
| 01.10.2026 ~23:10 | агент | root (`ssh_trendkey.py`) | Созданы `ssh_trendkey.py` и `requirements.txt` (подключение по паролю из `.env`) |
| 01.10.2026 23:17 | агент | root | Созданы пользователи `plegkody`, `dgutman`, `presentstan` (uid 1011–1013), добавлены в группу `sudo`, прописаны SSH-ключи с metapromt.com |
| 01.10.2026 ~23:20 | агент | root | Попытка установить `sudo` — не удалась: buster EOL, `security.debian.org` → 404. `/etc/sudoers` отсутствует |
| 01.10.2026 23:28 | агент | root | Инвентаризация сервера (создание этой карточки): IP, ОС, софт, сайты, пути, права |
| 01.10.2026 ~23:35 | агент | root | Создана группа `webdev` (gid 1014), в неё добавлены `plegkody`/`dgutman`/`presentstan`; выданы права на запись (`chgrp webdev` + `chmod -R g+rwX` + setgid на каталоги) на `metapromt.ru`, `test.metapromt.ru`, `iachallenge.ru`. Проверено: запись работает, на `dezr.ru` доступа нет |
| 01.10.2026 ~23:45 | агент | root | Установлен пакет `acl` (setfacl/getfacl 2.2.53) вручную через `.deb` из archive.debian.org (apt не работает — EOL). На 3 сайта задан default ACL `g:webdev:rwx` — новые файлы автоматически создаются с группой `webdev` и правами на запись (проверено на практике) |
| 05.10.2026 ~12:55 | агент | root (`ssh_trendkey.py`) | Диагностика жалобы «SSH пускает через раз». Причины: постоянный SSH-брутфорс (fail2ban sshd `Total failed 408094` / `banned 35861`, ~3 провала/мин), ISPmanager DDoS rate-limit (ipset `ispmgr_limit_req`, timeout 300, DROP-правило) и `MaxStartups 10:30:100`. Поднят `MaxStartups` до `30:100:200` + `systemctl reload ssh`. |
| 05.10.2026 ~12:56 | агент | root | Добавлен динамический whitelist IP разработчиков (не по статическим IP): ipsets `ispmgr_devs_whitelist` (IPv4) и `ispmgr_devs_whitelist6` (IPv6, hash:ip timeout 172800=48h) + ACCEPT-правило в начало INPUT (до DROP `ispmgr_limit_req`), pam_exec-хук `/usr/local/sbin/sshd-dev-whitelist.sh` (на успешный вход `dgutman`/`plegkody`/`presentstan` кладёт их IP в whitelist, refresh при каждом логине), systemd-юнит `ispmgr-dev-whitelist.service` (After=ispmanager-ddos). IP Дарьи `95.85.232.228` засижен вручную для немедленного эффекта. |
| 10.10.2026 ~14:00 | агент | локально (репо) | Реструктуризация metapromt_infra под мульти-серверную модель: карточка вынесена в `servers/trendkey/server.md`, доки — в `servers/trendkey/docs/`, скрипты — в `servers/trendkey/scripts/`. Секреты перенесены из корневого `.env` в git-ignored `secrets/trendkey.env` (ключ `SERVER_IP`→`SSH_HOST`, добавлены `SSH_PORT`/`SSH_TIMEOUT`). Вместо `ssh_trendkey.py` — `tools/ssh.py <alias>` и `tools/env.py`, общий модуль `common/env.py`. Доступ к серверу не менялся. |
| 02.11.2026 09:12 | агент | root (`tools/ssh.py trendkey`) | **Инцидент: все сайты недоступны (80/443 закрыты).** nginx в статусе `failed` с 01:54 (после перезагрузки сервера): `nginx: [emerg] could not build server_names_hash, you should increase server_names_hash_bucket_size: 32`. Причина — дефолт 32 символа в сборке nginx 1.20.2 от ISPmanager, при 7 vhost'ах (14 server_name) хеш не собирается. Исправление: в `/etc/nginx/nginx.conf` в блок `http {}` добавлена строка `server_names_hash_bucket_size 128;` (проверено: 32 — fail, 64 — ok, оставлено 128 с запасом). Бэкап: `/etc/nginx/nginx.conf.bak-20261102-091258`. `nginx -t` ok, `systemctl start nginx` → active, слушает 80/443. Внешне 200: metapromt.ru, test.metapromt.ru, iachallenge.ru, dezr.ru, opt.septolit.ru, partners.septolit.ru. Отдельно: `internal.dezr.ru` — истёк TLS-сертификат 11.09.2026 (не связано с инцидентом, сайт read-only для нас). |
| 03.11.2026 15:17 | агент | root (`tools/ssh.py trendkey`) | **Включён HTTP/2** на всех 7 HTTPS-vhost'ах по просьбе разработчика: в `/etc/nginx/vhosts/dezruser/*.conf` строки `listen 185.179.190.68:443 ssl;` заменены на `listen 185.179.190.68:443 ssl http2;` (скрипт `servers/trendkey/scripts/enable-http2.sh`, идемпотентный; бэкап `/etc/nginx/vhosts-backups/http2-20261103-151737/`). `nginx -t` ok, `systemctl reload nginx`; снаружи у всех 7 доменов ALPN = `h2`, HTTP/1.1-совместимость сохранена. Штатный переключатель панели недоступен — модуль `lib/web.so` не загружается. Детали: `servers/trendkey/docs/nginx-http2.md`. |

| 07.12.2026 10:15 | агент | plegkody (`tools/ssh.py trendkey`) | **Ротация SSH-ключа оператора.** Новый `plegkody_20261204` добавлен в `~/.ssh/authorized_keys`; старый `EwVc…` удалён (бэкап). Проверено новым ключом (старый — Permission denied). sudo на хосте нет. Детали: `metapromt_infra: docs/security/2026-12-07-rotations-and-litellm-v2.md`. |
