# Подключение разработчика к серверу MetaPromt (SSH, Windows / macOS)

> **Обезличенная инструкция** — подходит для любого разработчика, не привязана к именам.
> Если ты только что подключился к команде: администратор уже создал тебе **отдельного
> пользователя** на сервере и прописал твой **публичный SSH-ключ**. Вход — **только по ключу**,
> **под своим пользователем** (не под `root`).
>
> Адрес сервера берётся из реестра `~/.config/opencode/servers.yaml` по логическому ключу
> `metapromt-prod` (алиасы `prod`, `smartape-1`). Токены вида `{{metapromt-prod.ip}}`
> резолвятся там; при необходимости точное значение даёт администратор.

## 1. Коротко о системе

MetaPromt — мультитенантная платформа для работы с данными организации и AI-процессами:
портал (чат-боты и агенты, документы, задачи, каталог товаров), наблюдаемость LLM-вызовов
(Langfuse), автоматизация (n8n), маршрутизация LLM (LiteLLM). Всё размещено на одном
продуктивном сервере (Ubuntu), на котором работают **два изолированных контура**.

## 2. Сервер и контуры

- Сервер: `{{metapromt-prod.host}}` / `{{metapromt-prod.ip}}` (реестр: ключ `metapromt-prod`).
- Пользователь: твой личный (выдаёт администратор).

| Контур | Портал | Langfuse | n8n |
|---|---|---|---|
| **prod** | `portal.metapromt.ru` | `langfuse.metapromt.ru` | `n8n.metapromt.ru` |
| **test** | `portal.test.metapromt.ru` | `langfuse.test.metapromt.ru` | `n8n.test.metapromt.ru` |

Контуры **изолированы** (свои контейнеры, каталоги и порты), но живут на одном сервере.
Внутри:
- backend приложения: `metapromt-api` (prod, `127.0.0.1:8000`), `metapromt-api-test` (test, `127.0.0.1:8001`);
- БД PostgreSQL: `127.0.0.1:5455` (prod), `127.0.0.1:5456` (test).

## 3. Настройка SSH локально

### Windows (встроенный OpenSSH)

- Каталог: `C:\Users\<ТвоёИмя>\.ssh\` (создай, если нет).
- Файл конфига: `C:\Users\<ТвоёИмя>\.ssh\config` (создай, если нет).
- Приватный ключ положи в тот же каталог, например `C:\Users\<ТвоёИмя>\.ssh\<твой_ключ>`.

### macOS

```
mkdir -p ~/.ssh && chmod 700 ~/.ssh
```
- Файл конфига: `~/.ssh/config`.
- Приватный ключ: `~/.ssh/<твой_ключ>` с правами `chmod 600 ~/.ssh/<твой_ключ>`.

### Блок конфига (одинаков для Windows и macOS)

Добавь в конец файла `config`:

```
Host metapromt
    HostName {{metapromt-prod.ip}}
    User <твой_пользователь>
    Port 22
    IdentityFile ~/.ssh/<твой_ключ>
    IdentitiesOnly yes
    ServerAliveInterval 60
```

Примечания:
- `<твой_пользователь>` и `<твой_ключ>` выдаёт администратор.
- На Windows запись `~/.ssh/...` в `IdentityFile` тоже работает в современном OpenSSH; можно
  указать полный путь, например `C:\Users\<ТвоёИмя>\.ssh\<твой_ключ>`.
- `IdentitiesOnly yes` — чтобы использовался именно твой ключ.

## 4. Подключение и проверка

```
ssh metapromt
whoami
```

Должно вывести **твоё** имя пользователя. При первом подключении спросит про отпечаток ключа
сервера — ответь `yes`.

Если нужно без конфига, явно:

```
ssh -i ~/.ssh/<твой_ключ> <твой_пользователь>@{{metapromt-prod.ip}}
```

## 5. Карта каталогов и сервисов

| Что | Где |
|---|---|
| Код, прод-контур | `/srv/metapromt/repos/metapromt_platform` |
| Код, тест-контур | `/srv/metapromt/repos/metapromt_platform_test` |
| Настройки/секреты | `be/.env`, `be/.env.test` в соответствующем чекауте |
| UI прод | `/var/www/portal.metapromt.ru` |
| UI тест | `/var/www/portal.test.metapromt.ru` |
| Сервисы приложения | `metapromt-api`, `metapromt-api-test` |

## 6. Что можно делать

- читать и менять код, `git pull`, собирать UI (`npm ci && npm run build`);
- деплоить и перезапускать сервисы приложения:
  `sudo systemctl restart metapromt-api` (или `-test`), `sudo systemctl reload nginx`;
- смотреть логи: `journalctl -u metapromt-api --no-pager`, `ls /var/log/nginx`, `sudo docker logs <container>`;
- подключаться к БД: строки подключения — в `be/.env` / `be/.env.test` (хост `127.0.0.1`), клиент `psql`.

Полный набор прав и ограничения — в политике доступа команды (`team_access_policy.md`).
Заходить под `root` не нужно и нельзя.

## 7. Полезные команды

```
ssh metapromt "hostname; uptime"
ssh metapromt "sudo systemctl status metapromt-api --no-pager"
ssh metapromt "sudo docker ps"
```

## 8. Если что-то не так

- **`Permission denied (publickey)`** — проверь `User`, `IdentityFile`, `IdentitiesOnly yes`;
  на macOS убедись, что у ключа права `600`, а у каталога `~/.ssh` — `700`.
- **`Connection timed out`** — проверь интернет/VPN/прокси; серверы полезно добавить в
  «direct/bypass» VPN-клиента.
- По доступу и ключам — к администратору.
