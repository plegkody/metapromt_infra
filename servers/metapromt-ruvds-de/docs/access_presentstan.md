# Доступ Игоря (`presentstan`) — non-root SSH + LiteLLM v2 admin (26.12.2026)

**Сервер:** `metapromt-ruvds-de` (ruvds-de, 195.133.94.48)
**Основание:** запрос оператора от 26.12.2026 — возобновить доступ Игорю к LiteLLM
(смена ключей, статистика и пр.) без root-доступа.
**Статус:** выдан 26.12.2026, действует.
**Портал:** ⚠️ Portal not updated (26.12.2026, портал недоступен — VPN): запись в umbrella #1798 и дочерняя задача поставлены в локальный outbox (`~/.config/opencode/task-outbox/20261226T171200-ruvds-de-presentstan-access-create.json`, `…umbrella-note.json`) — синхронизировать при доступе к порталу.

## 1. Что выдано

| Слой | Что | Подробности |
|---|---|---|
| ОС | Пользователь `presentstan` (uid 1003, gid 1004) | shell `/bin/bash`; пароль заблокирован (`passwd -l`), вход только по SSH-ключу; группы — только собственная (`presentstan`) |
| SSH | Ключ `presentstan@gmail.com` (тот же, что был до отзыва 27.11.2026) | `/home/presentstan/.ssh/authorized_keys` (600, presentstan); вход `ssh presentstan@195.133.94.48` |
| LiteLLM v2 | Пользователь `presentstan@gmail.com`, роль `proxy_admin` | DB `litellm_v2`; admin API — только `127.0.0.1:4001` на сервере |
| LiteLLM v2 | Виртуальный ключ `presentstan_admin` (привязан к `presentstan@gmail.com`, модели — все) | значение — только в `/home/presentstan/ACCESS.txt` |
| LiteLLM v2 | Пароль для входа в Admin UI (`/ui`) | хранится в `LiteLLM_UserTable.password` как SHA-256; plaintext — только в `/home/presentstan/ACCESS.txt` |

Учётные данные (email-пароль UI и API-ключ) записаны **только** в
`/home/presentstan/ACCESS.txt` (600, owner `presentstan`); в чат/документы/репозиторий
не попадают. Ключ и пароль сгенерированы на сервере.

## 2. Как пользоваться

```bash
# 1) SSH (обычный пользователь)
ssh presentstan@195.133.94.48

# 2) LiteLLM v2 Admin UI — через SSH-туннель к admin-API (снаружи админка закрыта nginx)
ssh -L 8443:127.0.0.1:4001 presentstan@195.133.94.48
# затем в браузере: http://localhost:8443/ui  (логин presentstan@gmail.com + пароль из ACCESS.txt)

# 3) LiteLLM v2 Admin API — на сервере, localhost:4001
curl -s http://127.0.0.1:4001/key/list  -H "Authorization: Bearer <KEY из ACCESS.txt>"
curl -s http://127.0.0.1:4001/user/list -H "Authorization: Bearer <KEY>"
curl -s "http://127.0.0.1:4001/spend/logs?page_size=50" -H "Authorization: Bearer <KEY>"
curl -s "http://127.0.0.1:4001/global/spend/logs" -H "Authorization: Bearer <KEY>"
```

Публичный endpoint `https://llm.codoproject.ru` отдаёт только `/v1/*` (потребительский API);
админ-эндпоинты nginx пропускает только с `127.0.0.1` (см. `server_files/nginx/litellm.conf`).
База статистики — `litellm_v2` (`"LiteLLM_SpendLogs"`); пароль БД Игорю не выдавался.

## 3. Что НЕ выдано (принцип минимальных прав)

- **нет root SSH** — ключ в `/root/.ssh/authorized_keys` остаётся закомментированным (`#REVOKED …`);
- **нет sudo** (`sudo -l -U presentstan` → not allowed), **нет группы `docker`** (в группе только `root`);
- **нет nginx basic-auth** — `presentstan` не добавлен в `.htpasswd_litellm` / `.htpasswd_codoproject`
  (UI доступен через туннель напрямую к LiteLLM на `127.0.0.1:4001`);
- **нет доступа к секретам сервера** — `/etc/litellm2/secrets/*` (700 root), `/srv/litellm/.env` (600 root)
  и `/srv/litellm2/*` пользователю недоступны.

## 4. Принятый риск

Роль `proxy_admin` в LiteLLM даёт доступ к `/credentials` и `/model/info` (провайдерские ключи
OpenAI/DeepSeek/Perplexity/Recraft) через локальный admin-API/UI. Это **осознанное решение
оператора** — без него нельзя менять ключи LiteLLM. Смягчение по сравнению с периодом до 27.11.2026:
нет root-доступа (нельзя прочитать `.env`/дампы БД/master key), у v2 свой `LITELLM_SALT_KEY`
и секреты только в `/etc/litellm2/secrets` (Docker secrets). Компрометация учётки Игоря =
утечка провайдерских ключей через `/credentials` — при инциденте отзывать доступ и ротировать
ключи провайдеров.

## 5. Проверка (26.12.2026)

- `id presentstan` → `uid=1003 gid=1004 groups=1004(presentstan)`; `sudo -l -U presentstan` → not allowed;
- `getent group docker` → только `root`;
- от `presentstan`: чтение `/etc/litellm2/secrets/master_key`, `db_password`, `/srv/litellm/.env` → Permission denied;
- `curl http://127.0.0.1:4001/health` от `presentstan` → `401` (API доступен, нужна авторизация);
- `POST /v2/login` (email+пароль) → `200`; ключ `presentstan_admin`: `/key/list` → `200`; `/user/info` → `user_role: proxy_admin`;
- `LiteLLM_UserTable` (v2): `presentstan@gmail.com` | `proxy_admin`.

## 6. Как отозвать

```bash
# OS
passwd -l presentstan
rm -f /home/presentstan/.ssh/authorized_keys
# (полностью) userdel -r presentstan

# LiteLLM v2 (master key с сервера; остальные данные — удалить пользователя и его ключи)
MASTER=$(cat /etc/litellm2/secrets/master_key)
curl -s "http://127.0.0.1:4001/user/delete" -X POST \
  -H "Authorization: Bearer $MASTER" -H 'Content-Type: application/json' \
  -d '{"user_ids": ["<user_id presentstan@gmail.com>"]}'
# key/delete для ключа presentstan_admin (если остался), затем проверить /user/list и /key/list
rm -f /home/presentstan/ACCESS.txt
```

Бэкапы/история: ключ Игоря изначально был закомментирован в `/root/.ssh/authorized_keys`
(бэкап `/root/authorized_keys.bak.20261127_043602`); история отзыва 27.11.2026 —
`openai_key_incident_2026-11-27.md`.

## 7. Ссылки

- Карточка сервера: `servers/metapromt-ruvds-de/server.md`
- Инцидент 27.11.2026 (отзыв доступов): `docs/openai_key_incident_2026-11-27.md`
- План усиления безопасности: `docs/openai_key_hardening_plan.md`
- LiteLLM v2 (07.12.2026): `docs/security/2026-12-07-rotations-and-litellm-v2.md`
