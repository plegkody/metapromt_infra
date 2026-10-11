# Fail2ban на ruvds-de — whitelist (ignoreip) для LiteLLM

> **Зачем этот документ.** Прокси LiteLLM (`llm.codoproject.ru` → ruvds-de) защищён
> fail2ban-джейлами, которые **банят IP за HTTP 401**. Если наш собственный сервер
> (платформа/агенты/эвалуация) пришлёт неверный ключ и получит 401 — fail2ban забанит
> **весь IP сервера**, и весь трафик к LiteLLM с него отвалится (агенты перестанут отвечать).
> Поэтому доверенные исходные IP обязаны быть в `ignoreip`. При переезде на новый сервер
> его IP нужно добавить сюда — иначе повторится инцидент от 11.10.2026.

## 1. Где это настраивается

Единственный файл конфигурации джейлов:

```
/etc/fail2ban/jail.d/litellm.conf
```

Два джейла (оба — фильтр `nginx-401`, порт `443`, лог `/var/log/nginx/litellm_access.log`):

| Jail | maxretry | bantime | Назначение |
|---|---|---|---|
| `nginx-liteLLM-401` | 5 | 86400 (24 ч) | банит IP за 401 на LiteLLM |
| `nginx-liteLLM-admin` | 3 | 604800 (**7 дней**) | усиленный бан за 401 на админ-путях |

Ключевой параметр — **`ignoreip`**: список IP/сетей, которые НИКОГДА не банятся.

## 2. Текущий whitelist (ignoreip)

```
ignoreip = 91.219.151.244 94.198.52.193 45.132.17.216 172.17.0.0/16 172.18.0.0/16 172.19.0.0/16 127.0.0.0/8
```

Расшифровка:

| IP / сеть | Что это | Почему в whitelist |
|---|---|---|
| `91.219.151.244` | **продуктивный сервер MetaPromt (SmartApe, `metapromt-prod`)** | агенты + эвалуация бьют в LiteLLM отсюда; неверный ключ = 401 = само-бан всего сервера |
| `94.198.52.193` | вторичный публичный IP того же сервера (alias `ens3:0`) | тот же хост, второй адрес |
| `45.132.17.216` | сервер PLEGKODY `plegkody-ruvds-ru-my` | доверенный, исторически в списке |
| `172.17.0.0/16`, `172.18.0.0/16`, `172.19.0.0/16` | docker-подсети | локальный трафик |
| `127.0.0.0/8` | loopback | локальный трафик |

> ⚠️ **Продуктив и тест-контур живут на одном хосте (SmartApe) и выходят в интернет с
> одного IP.** Поэтому whitelisting одного IP покрывает оба контура. Любой новый сервер,
> с которого платформа/агенты/эвалуация ходят в LiteLLM, обязан быть здесь.

## 3. Как добавить IP в whitelist (процедура)

```bash
# 1) Бэкап
cp /etc/fail2ban/jail.d/litellm.conf /etc/fail2ban/jail.d/litellm.conf.bak-$(date +%Y%m%d-%H%M%S)

# 2) Заменить строку ignoreip (в обоих джейлах она одинаковая)
sed -i 's|^ignoreip = .*|ignoreip = 91.219.151.244 94.198.52.193 45.132.17.216 172.17.0.0/16 172.18.0.0/16 172.19.0.0/16 127.0.0.0/8|' \
  /etc/fail2ban/jail.d/litellm.conf

# 3) Применить без перезапуска службы
fail2ban-client reload

# 4) Проверить
grep -n '^ignoreip' /etc/fail2ban/jail.d/litellm.conf
for j in nginx-liteLLM-admin nginx-liteLLM-401; do echo "[$j]"; fail2ban-client get $j ignoreip; done
```

Через SSH-канал (`metapromt-ruvds-de`) удобнее передавать многострочный скрипт **base64**
(см. раздел «Экранирование в PowerShell» в навыке) — иначе PowerShell ломает кавычки.

## 4. Как разбанить уже забаненный IP

```bash
# Посмотреть, кто забанен
fail2ban-client status nginx-liteLLM-admin
fail2ban-client status nginx-liteLLM-401

# Снять бан конкретного IP
fail2ban-client set nginx-liteLLM-admin unbanip <IP>
fail2ban-client set nginx-liteLLM-401  unbanip <IP>
```

## 5. Инцидент 11.10.2026 (почему это важно)

- Новый продуктивный сервер (SmartApe, `91.219.151.244`) **не был** добавлен в `ignoreip`
  после переезда — там остался только старый PLEGKODY-адрес (`45.132.17.216`).
- Серия запросов к LiteLLM с **невалидным ключом** (интеграция организации содержала ключ в
  формате Langfuse `v1.1…` вместо LiteLLM `sk-…`) вернула **401**.
- Джейл `nginx-liteLLM-admin` забанил `91.219.151.244` на **7 дней**.
- Следствие: сервер (и **оба** контура на нём) потерял доступ к `llm.codoproject.ru:443`
  (соединение отклоняется), LLM-вызовы агентов зависали → агент не отвечал.
- Диагностический признак: с сервера `:443`/`:4000` — `connection refused`, а `:80` открыт;
  с рабочей станции `:443` — отвечает. Разница «прод работает / тест не работает» —
  иллюзорна: пострадал общий IP хоста.
- Исправление: `unbanip 91.219.151.244` + добавление серверных IP в `ignoreip` (см. §2–3).

## 6. Быстрая диагностика «LiteLLM недоступен с сервера»

```bash
# С самого сервера (SmartApe):
timeout 6 bash -c 'exec 3<>/dev/tcp/llm.codoproject.ru/443' && echo OPEN || echo CLOSED
curl -sS -m 15 -o /dev/null -w 'http=%{http_code}\n' https://llm.codoproject.ru/v1/models -H "Authorization: Bearer <валидный sk-ключ>"
# OPEN + http=200 → путь рабочий. CLOSED/refused → смотреть fail2ban (бан IP) и UFW.

# На ruvds-de:
fail2ban-client status nginx-liteLLM-admin
fail2ban-client status nginx-liteLLM-401
```
