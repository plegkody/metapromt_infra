# Общий доступ к репозиторию (группа `metapromt`) и пользователи команды

> Настройка сделана **26.08.2026** на production VM `metapromt.com` (84.252.143.236).
> Описывает модель прав на git checkout `/srv/metapromt/repos/metapromt_platform/`, чтобы несколько разработчиков могли работать с кодом **без `sudo`**, и единый порядок заведения пользователей команды.

## 1. Зачем это нужно

Раньше репозиторий принадлежал только `plegkody:plegkody`, а SSH-доступ второго разработчика (`dgutman`) был выдан по ключу в `authorized_keys` пользователя `plegkody` (на `metapromt.com`) и `root` (на `ruvds-de`). Это давало два дефекта:

1. **Общий аккаунт**: второй человек входил под чужим пользователем (или `root`), что размывает аудит «кто что делал».
2. **`sudo` для git**: чтобы редактировать код или `git pull`, приходилось использовать `sudo`, из‑за чего файлы и объекты `.git` создавались от `root` и ломали дальнейшую работу других участников.

Решение — **отдельный пользователь на каждого сотрудника** + **общая группа `metapromt`** как владелец репозитория, с setgid и `core.sharedRepository group`. Так все участники пишут в репозиторий от своего имени, а владение файлов остаётся согласованным.

## 2. Модель прав

| Объект | Владелец | Права | Пояснение |
|---|---|---|---|
| Группа `metapromt` | — | gid 1004 | разработчики, которым разрешён доступ к коду |
| Репозиторий (`.../metapromt_platform/`) | `plegkody:metapromt` | `drwxrwsr-x` (2775) | `s` = setgid: новые файлы наследуют группу `metapromt` |
| `.git/` | `plegkody:metapromt` | `drwxrwsr-x` | `core.sharedRepository=group` |
| `be/.env` | `plegkody:www-data` | `-rw-r-----` (640) | **не меняется** — `www-data` (API) читает через группу `www-data` |
| `platform_data/` | `www-data:www-data` | вне checkout | runtime-кэши (`.crawl4ai`, `playwright_browsers`) на SSD, не трогаем |
| `storage/` | `www-data:www-data` (`organizations/`), `root` (`data/`) | HDD | org-файлы и org-бэкапы (`organizations/`), pg_dump (`data/postgres-backups/`) |

Принцип:

- **Разработчики** (`plegkody`, `dgutman`) — в группе `metapromt`, имеют полный доступ (`rwx`) к checkout через группу.
- **`www-data`** (systemd `metapromt-api`) — **не** входит в группу `metapromt`; читает код через права «others» (`r-x`/`r`) и конфиг через `be/.env` (группа `www-data`). Ему не нужна запись в код — это осознанное ограничение.

## 3. Применённые команды (как настроено)

```bash
REPO=/srv/metapromt/repos/metapromt_platform

sudo groupadd -f metapromt
sudo usermod -aG metapromt plegkody
sudo usermod -aG metapromt dgutman

# группа-владелец + запись для группы + setgid на каталоги
sudo chgrp -R metapromt "$REPO"
sudo chmod -R g+rwX "$REPO"
sudo find "$REPO" -type d -exec chmod g+s {} +

# git создаёт новые файлы с group-write (совместная работа)
git -C "$REPO" config core.sharedRepository group

# .env оставляем читаемым для www-data
sudo chgrp www-data "$REPO/be/.env"
sudo chmod 640 "$REPO/be/.env"
```

Проверка:

```bash
getent group metapromt                       # plegkody,dgutman
ls -ld "$REPO" "$REPO/be" "$REPO/.git"       # drwxrwsr-x ... metapromt
git -C "$REPO" config core.sharedRepository  # group
sudo su -s /bin/bash dgutman -c "touch '$REPO/be/.wtest' && rm -f '$REPO/be/.wtest' && echo OK"
```

## 4. Пользователь Дарья — `dgutman`

Отдельный пользователь на обоих серверах, публичный ключ `gluush@gmail.com` (`ssh-ed25519`).

### 4.1 `metapromt.com` (84.252.143.236)

| Параметр | Значение |
|---|---|
| Пользователь | `dgutman` (uid 1001) |
| Группы | `dgutman`, `www-data`, `docker`, `metapromt` |
| Sudo | `/etc/sudoers.d/dgutman` → `dgutman ALL=(ALL) NOPASSWD: ALL` |
| SSH-ключ | `/home/dgutman/.ssh/authorized_keys` |

### 4.2 `ruvds-de` (195.133.94.48)

| Параметр | Значение |
|---|---|
| Пользователь | `dgutman` (uid 1002) |
| Группы | `dgutman`, `sudo`, `docker` |
| Sudo | `/etc/sudoers.d/dgutman` → `dgutman ALL=(ALL) NOPASSWD: ALL` |
| SSH-ключ | `/home/dgutman/.ssh/authorized_keys` |

Её ключ **удалён** из общих аккаунтов: `/home/plegkody/.ssh/authorized_keys` (metapromt) и `/root/.ssh/authorized_keys` (ruvds-de).

### 4.3 SSH config для Дарьи (локально, `~/.ssh/config`)

```
Host metapromt.com
    HostName 84.252.143.236
    User dgutman
    Port 22
    IdentityFile ~/.ssh/<её_приватный_ключ>
    IdentitiesOnly yes
    AddKeysToAgent yes
    ServerAliveInterval 60
    ServerAliveCountMax 3

Host ruvds-de
    HostName 195.133.94.48
    User dgutman
    Port 22
    IdentityFile ~/.ssh/<её_приватный_ключ>
    IdentitiesOnly yes
    AddKeysToAgent yes
    ServerAliveInterval 60
    ServerAliveCountMax 3
```

## 5. Runbook: заведение нового разработчика

Повторить на каждом сервере, куда нужен доступ.

```bash
# 1) пользователь + группы (на metapromt — docker,www-data,metapromt; на ruvds-de — docker,sudo)
sudo useradd -m -s /bin/bash <login>
sudo usermod -aG docker,www-data,metapromt <login>

# 2) ключ
sudo mkdir -p /home/<login>/.ssh
echo '<публичный_ключ>' | sudo tee /home/<login>/.ssh/authorized_keys >/dev/null
sudo chmod 700 /home/<login>/.ssh
sudo chmod 600 /home/<login>/.ssh/authorized_keys
sudo chown -R <login>:<login> /home/<login>/.ssh

# 3) sudo (по согласованию с владельцем)
echo '<login> ALL=(ALL) NOPASSWD: ALL' | sudo tee /etc/sudoers.d/<login> >/dev/null
sudo chmod 440 /etc/sudoers.d/<login>

# 4) (только metapromt) доступ к коду через общую группу
sudo usermod -aG metapromt <login>
```

Не забыть: новый участник должен **перелогиниться** (новая SSH-сессия), чтобы группа `metapromt` применилась.

## 6. См. также

- `docs/dev/team-git-workflow-two-developers-ru.md` — процесс веток/PR/review для двух разработчиков.
- `metapromt_infra: servers/_archive/metapromt-vm-ru-1/docs/backend_env_permissions_and_migrations.md` — права на `be/.env`, `www-data` и Alembic.
- `metapromt_infra: servers/_archive/metapromt-vm-ru-1/docs/full_bootstrap_runbook.md` — полное развёртывание VM с нуля.
