# Подключение к серверу trendkey-server (инструкция для разработчиков)

Сервер: **185.179.190.68** (панель ISPmanager, Debian 10). Каждый подключается под своим
пользователем по SSH-ключу — так же, как к metapromt.com. Работать нужно НЕ под root.

## Кто под каким пользователем

| Человек | Пользователь | Ваш публичный ключ (уже прописан на сервере) |
|---|---|---|
| Павел | `plegkody` | `plegkody@codoproject.ru` |
| Дарья | `dgutman` | `gluush@gmail.com` |
| Игорь | `presentstan` | `presentstan@gmail.com` |

## Шаг 1. Открыть (или создать) файл конфигурации SSH

- **Windows 11**: `C:\Users\<ВашеИмя>\.ssh\config`
- **macOS**: `~/.ssh/config` (то есть `/Users/<ВашеИмя>/.ssh/config`)

Если файла `config` нет — создайте его (обычный текстовый файл без расширения).

## Шаг 2. Добавить в конец файла ОДИН блок — свой

### Павел (`plegkody`)

```
Host trendkey-server
    HostName 185.179.190.68
    User plegkody
    Port 22
    IdentityFile ~/.ssh/plegkody2
    IdentitiesOnly yes
    ServerAliveInterval 60
```

### Дарья (`dgutman`)

```
Host trendkey-server
    HostName 185.179.190.68
    User dgutman
    Port 22
    IdentityFile ~/.ssh/<путь к вашему ключу>
    IdentitiesOnly yes
    ServerAliveInterval 60
```

### Игорь (`presentstan`)

```
Host trendkey-server
    HostName 185.179.190.68
    User presentstan
    Port 22
    IdentityFile ~/.ssh/<путь к вашему ключу>
    IdentitiesOnly yes
    ServerAliveInterval 60
```

Где `<путь к вашему ключу>` — это ваш **приватный** ключ (файл **без** расширения `.pub`), тот же,
что вы уже используете для входа на metapromt.com. Посмотреть свои ключи:
- macOS: `ls ~/.ssh/`
- Windows: `dir C:\Users\<ВашеИмя>\.ssh\`

> macOS: приватный ключ должен иметь права `600` — `chmod 600 ~/.ssh/<ключ>`. Если ключ уже
> используется для metapromt.com, ничего делать не нужно.

## Шаг 3. Проверить подключение

- **Windows 11** (PowerShell или Командная строка) и **macOS** (Терминал) одинаково:

```
ssh trendkey-server
```

При первом подключении спросит про отпечаток ключа сервера — введите `yes`.

Всё в порядке, если открылась сессия вида `plegkody@v742201:~$` (у каждого — своё имя) и команда
`whoami` возвращает вашего пользователя. Для выхода — `exit`.

## Что можно делать

Пользователи `plegkody`, `dgutman`, `presentstan` входят в группу `webdev` и имеют права на
**редактирование файлов** трёх сайтов:

| Сайт | Путь на сервере |
|---|---|
| metapromt.ru | `/var/www/dezruser/data/www/metapromt.ru/` |
| test.metapromt.ru | `/var/www/dezruser/data/www/test.metapromt.ru/` |
| iachallenge.ru | `/var/www/dezruser/data/www/iachallenge.ru/` |

Остальные сайты сервера — только на чтение.
