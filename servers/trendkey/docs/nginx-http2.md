# HTTP/2 на nginx (TrendKey, 185.179.190.68)

## Что и зачем

03.11.2026 разработчик попросил включить HTTP/2 на хостинге TrendKey — из‑за медленной
загрузки фронтенда `iachallenge.ru` на части компьютеров и телефонов. По HTTP/1.1 браузер
держит ~6 соединений на origin, поэтому ресурсы страниц скачиваются очередями. HTTP/2 даёт
мультиплексирование запросов по одному TLS-соединению и сжатие заголовков — страницы с
большим числом ресурсов грузятся быстрее. Код приложений менять не нужно: протокол
согласуется через TLS ALPN, старые клиенты автоматически остаются на HTTP/1.1.

> Транспорт — не корень проблемы: сам лендинг собран как тяжёлый JS-бандл (~1,7 МБ) и
> рендерится в браузере (задача #103). HTTP/2 даёт частичный выигрыш, полное ускорение —
> за облегчением фронта.

## Как включено

Сборка `nginx/1.20.2` от ISPmanager содержит модуль `ngx_http_v2_module` (проверено
`nginx -V`), но в vhost'ах HTTP/2 не был включён. В nginx до 1.25.1 HTTP/2 включается
только параметром директивы `listen`, поэтому правка сделана в каждом HTTPS-vhost'е:

```
listen 185.179.190.68:443 ssl;        ->   listen 185.179.190.68:443 ssl http2;
```

Затронуты все 7 vhost'ов (`/etc/nginx/vhosts/dezruser/*.conf`):
`metapromt.ru`, `test.metapromt.ru`, `iachallenge.ru`, `dezr.ru`, `internal.dezr.ru`,
`opt.septolit.ru`, `partners.septolit.ru`.

Работы выполнены скриптом `servers/trendkey/scripts/enable-http2.sh` (root через
`python tools/ssh.py trendkey --batch ...`): скрипт идемпотентен, перед правкой делает
бэкап в `/etc/nginx/vhosts-backups/http2-<timestamp>/` с `manifest.tsv`, после правки
выполняет `nginx -t` и при ошибке восстанавливает файлы.

Бэкап этой правки: `/etc/nginx/vhosts-backups/http2-20261103-151737/`.

## Проверка

- `nginx -t` — `syntax is ok`, `test is successful`; `systemctl reload nginx` — без ошибок.
- `ss -lntp | grep :443` — слушается `185.179.190.68:443`.
- Согласование протокола (ALPN) снаружи, со станции оператора:

  ```
  python - <<'PY'
  import ssl, socket
  ctx = ssl.create_default_context(); ctx.check_hostname = False; ctx.verify_mode = ssl.CERT_NONE
  ctx.set_alpn_protocols(["h2", "http/1.1"])
  for d in ["metapromt.ru", "test.metapromt.ru", "iachallenge.ru", "dezr.ru",
            "internal.dezr.ru", "opt.septolit.ru", "partners.septolit.ru"]:
      with socket.create_connection((d, 443), timeout=15) as s:
          with ctx.wrap_socket(s, server_hostname=d) as ss:
              print(d, "->", ss.selected_alpn_protocol())
  PY
  ```

  Результат: у всех 7 доменов `selected_alpn_protocol()` = `h2`.
- HTTP/1.1-совместимость: обычные HTTPS-запросы по-прежнему отдают те же коды
  (`metapromt.ru` 200, `test.metapromt.ru` 301 и т.д.).

> Локальный `curl.exe` со станции оператора собран с Schannel и **без** функции `HTTP2`
> (`curl --version` → в Features нет HTTP2), поэтому он показывает `1.1` независимо от
> сервера. Для проверки использовать ALPN-скрипт на Python (выше) или `openssl s_client -alpn h2`.

## Персистентность (важно)

ISPmanager генерирует `/etc/nginx/vhosts/*/*.conf` из своих шаблонов. Если vhost'ы будут
перегенерированы панелью (смена настроек сайта/SSL, обновление панели), параметр `http2`
может пропасть. После любых работ в панели:

1. `grep -rn ':443' /etc/nginx/vhosts/` — убедиться, что в строках `listen ... ssl` есть `http2`;
2. если пропал — повторно выполнить `enable-http2.sh` и `nginx -t`.

Штатный переключатель панели («Настройки веб-сервера» → «Включить HTTP/2», форма
`websettings`) на этом сервере недоступен: модуль панели `lib/web.so` не загружается
(`undefined symbol: _ZTIN7isp_api17HappyFilterActionE`, см. §6 карточки сервера).
Поэтому включение сделано на уровне конфигов nginx.

## Откат

```
# вернуть конкретный vhost из бэкапа
cp -a /etc/nginx/vhosts-backups/http2-20261103-151737/_etc_nginx_vhosts_dezruser_metapromt.ru.conf \
      /etc/nginx/vhosts/dezruser/metapromt.ru.conf
# или убрать параметр из всех vhost'ов
sed -i -E 's/^(.*listen[^;]*:443[^;]*ssl) http2;/\1;/' /etc/nginx/vhosts/*/*.conf
nginx -t && systemctl reload nginx
```

## Ограничения

- `internal.dezr.ru` отдаёт ошибку (истёк TLS-сертификат, задача #811) — HTTP/2 там
  согласуется, но сайт, как и раньше, открывается с предупреждением/ошибкой.
- HTTP/2 работает только по HTTPS; HTTP (порт 80) остаётся HTTP/1.1 (там редирект на HTTPS).
- TLS 1.0/1.1 в конфиге включены, но браузеры для HTTP/2 требуют TLS 1.2+ и при более
  старом протоколе просто остаются на HTTP/1.1 — отказа нет.
