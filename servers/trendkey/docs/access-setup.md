# Настройка SSH-доступа к серверу trendkey-server

Цель — дать разработчикам (Pavel / `plegkody`, Daria / `dgutman` и Igor / `presentstan`) доступ по публичным ключам
так же, как это сделано на сервере `metapromt.com`. Работать не под `root`, а под выделенными
пользователями.

## Исходные данные

| Параметр | Значение |
|---|---|
| Домен / адрес сайта | `<адрес сайта>` |
| IP-адрес | `<IP-адрес>` |
| Начальный пользователь | `root` |
| Пароль root | `<пароль>` |
| Хост-алиас (локальный) | `trendkey-server` |

Ключи уже существуют (те же, что используются для `metapromt.com`):
- Pavel → `~/.ssh/plegkody2`
- Daria → ключ `gluush@gmail.com`
- Igor → ключ `presentstan@gmail.com`

## Шаг 1. Первичный вход по паролю

```powershell
ssh root@<IP-адрес>
```

## Шаг 2. Создать выделенных пользователей

```bash
adduser --disabled-password --gecos "" plegkody
adduser --disabled-password --gecos "" dgutman
adduser --disabled-password --gecos "" presentstan
```

## Шаг 3. Добавить публичные ключи

```bash
mkdir -p /home/plegkody/.ssh /home/dgutman/.ssh /home/presentstan/.ssh
```

Вставить соответствующий публичный ключ в файлы:
- `/home/plegkody/.ssh/authorized_keys` → ключ `plegkody2`
- `/home/dgutman/.ssh/authorized_keys` → ключ `gluush@gmail.com`
- `/home/presentstan/.ssh/authorized_keys` → ключ `presentstan@gmail.com`

Затем выставить права и владельцев:

```bash
chmod 700 /home/plegkody/.ssh /home/dgutman/.ssh /home/presentstan/.ssh
chmod 600 /home/plegkody/.ssh/authorized_keys /home/dgutman/.ssh/authorized_keys /home/presentstan/.ssh/authorized_keys
chown -R plegkody:plegkody /home/plegkody/.ssh
chown -R dgutman:dgutman /home/dgutman/.ssh
chown -R presentstan:presentstan /home/presentstan/.ssh
```

## Шаг 4. Настроить sudo без пароля

```bash
usermod -aG sudo plegkody
usermod -aG sudo dgutman
usermod -aG sudo presentstan
echo "plegkody ALL=(ALL) NOPASSWD: ALL" > /etc/sudoers.d/plegkody
echo "dgutman ALL=(ALL) NOPASSWD: ALL" > /etc/sudoers.d/dgutman
echo "presentstan ALL=(ALL) NOPASSWD: ALL" > /etc/sudoers.d/presentstan
```

## Шаг 5. Настроить локальный `~/.ssh/config` (на машинах разработчиков)

```
Host trendkey-server
    HostName <IP-адрес>
    User plegkody
    Port 22
    IdentityFile ~/.ssh/plegkody2
    IdentitiesOnly yes
    AddKeysToAgent yes
    ServerAliveInterval 60
    ServerAliveCountMax 3
```

У Daria — свой блок с `User dgutman`, у Igor — с `User presentstan`, каждый со своим `IdentityFile`.

## Шаг 6. Проверить подключение

```powershell
ssh trendkey-server "whoami; hostname"
```

## Шаг 7. (Опционально) Запретить вход под root и по паролю

Только после того, как ключевой доступ проверен:

```bash
# в /etc/ssh/sshd_config:
PermitRootLogin no
PasswordAuthentication no

systemctl reload ssh
```

## Шаг 8. Создать навык (skill) `trendkey-server`

По образцу `metapromt-vm-ru-1`: описать сервер, SSH-алиас, структуру каталогов хостинга и
типовые команды.
