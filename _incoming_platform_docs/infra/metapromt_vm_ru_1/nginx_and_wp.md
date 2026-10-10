Ниже — обновлённая инструкция под сценарий, где **один Nginx является edge reverse proxy** для нескольких сервисов на одном домене:

- `metapromt.com` и некоторые поддомены (например, `portal.metapromt.com`) → **Python FastAPI** (reverse proxy).
- `*.test-blog.metapromt.com` → **WordPress**, причём **отдельный WordPress-инстанс на каждого клиента** (отдельная папка + отдельная БД).
- в будущем могут добавляться другие сервисы: например `n8n.metapromt.com` → n8n.

Цель — сделать так, чтобы добавление новых сервисов/клиентов было безопасным и предсказуемым: отдельные upstream’ы, понятные server blocks, TLS через Let’s Encrypt.

---

# 0) Архитектура (Вариант A): Nginx на VM + сервисы на localhost

В этой инструкции используется только вариант A:

- Nginx слушает 80/443 и маршрутизирует по `server_name`.
- FastAPI, n8n и т.п. работают на `127.0.0.1:<port>`, наружу не торчат.
- Для WordPress: отдельные каталоги и БД; Nginx направляет запросы на нужный каталог по поддомену.

Best practice для такого сценария: маршрутизация **по поддоменам** (а не по путям) — чище для независимых сервисов (WordPress, n8n, портал, API).

---

# 1) DNS: записи на ваш сервер

Пример (IP замените на ваш):

- `A` запись: `metapromt.com` → `84.252.143.236`
- `A` запись: `portal.metapromt.com` → `84.252.143.236`
- `A` запись: `n8n.metapromt.com` → `84.252.143.236`
- `A` запись: `test-blog.metapromt.com` → `84.252.143.236`
- `A` запись (wildcard): `*.test-blog.metapromt.com` → `84.252.143.236`

>>> настроено для metapromt.com запись A * на 84.252.143.236

Проверка на ПК:

```bat
nslookup metapromt.com
nslookup portal.metapromt.com
nslookup n8n.metapromt.com
nslookup rocketwork.test-blog.metapromt.com
```
>>> DONE

---

# 2) Установка Nginx + PHP-FPM + MariaDB

На сервере (Ubuntu 22.04):

```bash
sudo apt update && sudo apt -y upgrade
sudo apt -y install nginx mariadb-server unzip curl
sudo apt -y install php-fpm php-mysql php-curl php-gd php-xml php-mbstring php-zip php-intl php-imagick
```
>>>DONE

Запуск Nginx:

```bash
sudo systemctl enable --now nginx
sudo systemctl status nginx --no-pager
```
>>>DONE

---

# 3) FastAPI: запуск сервиса и reverse proxy через Nginx

## 3.1 Как запускать FastAPI (best practice)

Рекомендуемая схема на VM: `uvicorn` под `systemd` слушает `127.0.0.1:8000`, а Nginx проксирует наружу.

Пример systemd unit (идея; конкретику под ваш проект/venv):

```bash
sudo nano /etc/systemd/system/metapromt-api.service
```

```ini
[Unit]
Description=MetaPromt FastAPI
After=network.target

[Service]
User=www-data
Group=www-data
WorkingDirectory=/opt/metapromt/be
Environment="PYTHONUNBUFFERED=1"
ExecStart=/opt/metapromt/venv/bin/uvicorn src.main:app --host 127.0.0.1 --port 8000
Restart=always
RestartSec=2

[Install]
WantedBy=multi-user.target
```

Активировать:

```bash
sudo systemctl daemon-reload
sudo systemctl enable --now metapromt-api
sudo systemctl status metapromt-api --no-pager
```

>>> SKIPPED настрою FastAPI Service позже. Сейчас мне нужно WordPress настроить

## 3.2 Nginx конфиг для metapromt.com и portal.metapromt.com → FastAPI

Создайте `/etc/nginx/sites-available/metapromt-api`:

```bash
sudo nano /etc/nginx/sites-available/metapromt-api
```

```nginx
#
# Нужен для корректного "Connection: upgrade" при WebSocket (и не мешает обычным запросам).
# Важно: директива `map` должна находиться в http-контексте; на Ubuntu `sites-enabled/*`
# обычно подключаются внутри `http { ... }`, поэтому размещение map в начале файла ок.
#
map $http_upgrade $connection_upgrade {
    default upgrade;
    ''      close;
}

upstream metapromt_fastapi {
    server 127.0.0.1:8000;
    keepalive 32;
}

server {
    listen 80;
    server_name metapromt.com portal.metapromt.com;

    # Если у вас будут загрузки файлов — заранее задайте лимит.
    client_max_body_size 50m;

    access_log /var/log/nginx/metapromt_api.access.log;
    error_log  /var/log/nginx/metapromt_api.error.log;

    location / {
        proxy_pass http://metapromt_fastapi;
        proxy_http_version 1.1;

        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;

        # WebSocket / SSE friendly.
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection $connection_upgrade;

        proxy_read_timeout 300s;
        proxy_send_timeout 300s;
    }
}
```

Включите конфиг и проверьте:

```bash
sudo ln -s /etc/nginx/sites-available/metapromt-api /etc/nginx/sites-enabled/
sudo nginx -t
sudo systemctl reload nginx
```

>>> SKIPPED настрою FastAPI Service позже. Сейчас мне нужно WordPress настроить


---

# 4) WordPress: отдельная БД на каждую компанию

Откройте MariaDB:

```bash
sudo mysql
```

Пример для клиента `rocketwork`:

```sql
CREATE DATABASE wp_rocketwork DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE USER 'wp_rocketwork'@'localhost' IDENTIFIED BY 'LE-IikIGuO8B9xlD';
GRANT ALL PRIVILEGES ON wp_rocketwork.* TO 'wp_rocketwork'@'localhost';
FLUSH PRIVILEGES;
```
>>>DONE

Повторите для каждого клиента (другая БД/пользователь/пароль). Затем:

```sql
EXIT;
```

---

# 5) WordPress: каталоги сайтов и установка

Делаем отдельный каталог на каждый сайт:

```bash
sudo mkdir -p /var/www/rocketwork.test-blog.metapromt.com
sudo mkdir -p /var/www/another-organization.test-blog.metapromt.com
```

Скачайте WordPress один раз:

```bash
cd /tmp
curl -LO https://wordpress.org/latest.tar.gz
tar -xzf latest.tar.gz
```

Установите в разные папки:

```bash
sudo rsync -a wordpress/ /var/www/rocketwork.test-blog.metapromt.com/
sudo rsync -a wordpress/ /var/www/another-organization.test-blog.metapromt.com/
```

Права:

```bash
sudo chown -R www-data:www-data /var/www/rocketwork.test-blog.metapromt.com
sudo chown -R www-data:www-data /var/www/another-organization.test-blog.metapromt.com

sudo find /var/www -type d -exec chmod 755 {} \;
sudo find /var/www -type f -exec chmod 644 {} \;
```

>>>DONE

---

# 6) WordPress: wp-config.php для каждой компании

Пример для `rocketwork.test-blog.metapromt.com`:

```bash
cd /var/www/rocketwork.test-blog.metapromt.com
sudo cp wp-config-sample.php wp-config.php
sudo nano wp-config.php
```

Параметры БД:

```php
define('DB_NAME', 'wp_rocketwork');
define('DB_USER', 'wp_rocketwork');
define('DB_PASSWORD', 'LE-IikIGuO8B9xlD');
define('DB_HOST', 'localhost');
define('DB_CHARSET', 'utf8mb4');
```
>>>DONE

Опционально (стабильность URL):

```php
define('WP_HOME', 'https://rocketwork.test-blog.metapromt.com');
define('WP_SITEURL', 'https://rocketwork.test-blog.metapromt.com');
```
>>>SKIPPED, will see if required

Секретные ключи:

```bash
curl -s https://api.wordpress.org/secret-key/1.1/salt/
```
plegkody@metapromt-vm-ru-1:/var/www/rocketwork.test-blog.metapromt.com$ curl -s https://api.wordpress.org/secret-key/1.1/salt/
define('AUTH_KEY',         'MCp-9Gm{cK:|-#NonNpPWN}w]&x]$;bOuT}<$62$8q<i~aQ*A?J:|.mzaaC^OxE<');
define('SECURE_AUTH_KEY',  'BRmv/J-X aa72Ne*Htc;_LV-au:+KNhMVb4*d^<jLaL1-|67J+b8vNIO@WBt;zUc');
define('LOGGED_IN_KEY',    'HJ<!EFXnN!fh%q=boQXB-R0>l)n5DyIL.xb5z/?sH^4G,jWi1g|>SS;9.r4!zc@?');
define('NONCE_KEY',        '$+4D=7na|y+l:/B{BQI]&S4]0f Lx6-jC1KsRXL,|BzP<i7g[5dnNuO:xp[ Vbb(');
define('AUTH_SALT',        '2sfb^T*F~>rnDF`;B7f}SrKwxutjZo`&D8j+vvEz7dj66+`vDx=_&MtoYkt>5#Zn');
define('SECURE_AUTH_SALT', '%0Tf iy#/^IQ[[w}1GZja-M)3 ?CaKWqO@GaA)!_rkS6ivGUYf/_1Mv{--_~x39+');
define('LOGGED_IN_SALT',   '+e|=qc|c?RuU2{l86{Eknh]?$Pj]IB1xp6.x[-S2eHQ*oxCUrf#K[3A:>-ey5Bdi');
define('NONCE_SALT',       'WH(UrrC|.tkf@h(-igV2Szk&r6@g;Dxq.G.yuZm:2yAh~wJL+wey3-pcwJiar7Y+');

Скопируйте в `wp-config.php` вместо блока AUTH/SECURE keys.
>>>DONE

Повторите для каждого клиента (своё имя БД/пользователя/пароля и свой домен).

---

# 7) Nginx: WordPress по wildcard поддоменам (*.test-blog.metapromt.com)

Используем один wildcard server block с безопасным захватом имени клиента.

Создайте `/etc/nginx/sites-available/test-blog-wp`:

```bash
sudo nano /etc/nginx/sites-available/test-blog-wp
```

```nginx
# Поддержка "Connection: upgrade" (для совместимости; если не используете WS — не мешает).
map $http_upgrade $connection_upgrade {
    default upgrade;
    ''      close;
}

server {
    listen 80;
    server_name ~^(?<tenant>[a-z0-9-]+)\.test-blog\.metapromt\.com$;

    # tenant ограничен regex’ом => нет ".." и прочих инъекций пути.
    set $site_root /var/www/$tenant.test-blog.metapromt.com;

    root $site_root;
    index index.php index.html;

    access_log /var/log/nginx/test_blog_wp.access.log;
    error_log  /var/log/nginx/test_blog_wp.error.log;

    location / {
        try_files $uri $uri/ /index.php?$args;
    }

    location ~ \.php$ {
        include snippets/fastcgi-php.conf;
        fastcgi_pass unix:/run/php/php8.1-fpm.sock;
    }

    location ~ /\. {
        deny all;
    }
}
```

Включите:

```bash
sudo ln -s /etc/nginx/sites-available/test-blog-wp /etc/nginx/sites-enabled/
sudo nginx -t
sudo systemctl reload nginx
```
>>>DONE

Важно: для каждого нового клиента вы добавляете **только** папку `/var/www/<tenant>.test-blog.metapromt.com` и БД — конфиг Nginx не растёт.

Примечание про HTTPS без wildcard сертификата:

- wildcard server block (regex) удобен, но `certbot --nginx` часто **не умеет корректно “приклеиваться” к regex server_name**.
- поэтому при выпуске отдельного сертификата на конкретный поддомен (`rocketwork.test-blog.metapromt.com`) certbot может изменить `/etc/nginx/sites-enabled/default`, и домен начнёт открывать **дефолтную страницу nginx** (Welcome to nginx).
- чтобы избежать этого, делайте **отдельный site-конфиг под конкретного клиента** (точный `server_name`) — и уже его “подхватит” certbot.

---

# 8) SSL (HTTPS) через Let’s Encrypt

Установка certbot:

```bash
sudo apt -y install certbot python3-certbot-nginx
```

## 8.1 Для metapromt.com / portal.metapromt.com / n8n.metapromt.com (HTTP-01)

```bash
sudo certbot --nginx -d metapromt.com -d portal.metapromt.com -d n8n.metapromt.com
```

```
plegkody@metapromt-vm-ru-1:/var/www/rocketwork.test-blog.metapromt.com$ sudo certbot --nginx -d metapromt.com -d portal.metapromt.com -d n8n.metapromt.com
Saving debug log to /var/log/letsencrypt/letsencrypt.log
Enter email address (used for urgent renewal and security notices)
 (Enter 'c' to cancel): plegkody@codoproject.ru

- - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - -
Please read the Terms of Service at
https://letsencrypt.org/documents/LE-SA-v1.6-August-18-2025.pdf. You must agree
in order to register with the ACME server. Do you agree?
- - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - -
(Y)es/(N)o: y

- - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - -
Would you be willing, once your first certificate is successfully issued, to
share your email address with the Electronic Frontier Foundation, a founding
partner of the Let's Encrypt project and the non-profit organization that
develops Certbot? We'd like to send you email about our work encrypting the web,
EFF news, campaigns, and ways to support digital freedom.
- - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - -
(Y)es/(N)o: n
Account registered.
Requesting a certificate for metapromt.com and 2 more domains

Successfully received certificate.
Certificate is saved at: /etc/letsencrypt/live/metapromt.com/fullchain.pem
Key is saved at:         /etc/letsencrypt/live/metapromt.com/privkey.pem
This certificate expires on 2026-04-19.
These files will be updated when the certificate renews.
Certbot has set up a scheduled task to automatically renew this certificate in the background.

Deploying certificate
Successfully deployed certificate for metapromt.com to /etc/nginx/sites-enabled/default
Successfully deployed certificate for portal.metapromt.com to /etc/nginx/sites-enabled/default
Successfully deployed certificate for n8n.metapromt.com to /etc/nginx/sites-enabled/default
Congratulations! You have successfully enabled HTTPS on https://metapromt.com, https://portal.metapromt.com, and https://n8n.metapromt.com

- - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - -
If you like Certbot, please consider supporting our work by:
 * Donating to ISRG / Let's Encrypt:   https://letsencrypt.org/donate
 * Donating to EFF:                    https://eff.org/donate-le
- - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - -
```
>>>DONE

## 8.2 Для WordPress клиентов: отдельный сертификат на каждый поддомен (без wildcard)

Если вы не хотите настраивать wildcard через DNS-01, можно выпускать **отдельный сертификат на каждый клиентский поддомен** через HTTP-01 (так же, как для `metapromt.com`, `portal.metapromt.com`, `n8n.metapromt.com`).

Важно: перед тем как запускать `certbot --nginx -d rocketwork.test-blog.metapromt.com`, убедитесь, что в Nginx уже есть **отдельный server block** с точным:

- `listen 80;`
- `server_name rocketwork.test-blog.metapromt.com;`
- `root /var/www/rocketwork.test-blog.metapromt.com;`

Иначе certbot может добавить домен в `/etc/nginx/sites-enabled/default`, и вы увидите “Welcome to nginx!” вместо WordPress.

Пример для RocketWork:

```bash
sudo certbot --nginx -d rocketwork.test-blog.metapromt.com
```
```
plegkody@metapromt-vm-ru-1:/var/www/rocketwork.test-blog.metapromt.com$ sudo certbot --nginx -d rocketwork.test-blog.metapromt.com
Saving debug log to /var/log/letsencrypt/letsencrypt.log
Requesting a certificate for rocketwork.test-blog.metapromt.com

Successfully received certificate.
Certificate is saved at: /etc/letsencrypt/live/rocketwork.test-blog.metapromt.com/fullchain.pem
Key is saved at:         /etc/letsencrypt/live/rocketwork.test-blog.metapromt.com/privkey.pem
This certificate expires on 2026-04-19.
These files will be updated when the certificate renews.
Certbot has set up a scheduled task to automatically renew this certificate in the background.

Deploying certificate
Successfully deployed certificate for rocketwork.test-blog.metapromt.com to /etc/nginx/sites-enabled/default
Congratulations! You have successfully enabled HTTPS on https://rocketwork.test-blog.metapromt.com

- - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - -
If you like Certbot, please consider supporting our work by:
 * Donating to ISRG / Let's Encrypt:   https://letsencrypt.org/donate
 * Donating to EFF:                    https://eff.org/donate-le
- - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - -
```

Проверка (опционально):

```bash
sudo certbot certificates
```
```
plegkody@metapromt-vm-ru-1:/var/www/rocketwork.test-blog.metapromt.com$ sudo certbot certificates
Saving debug log to /var/log/letsencrypt/letsencrypt.log

- - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - -
Found the following certs:
  Certificate Name: metapromt.com
    Serial Number: 65054fa6992db7200991d29e5059d674412
    Key Type: RSA
    Domains: metapromt.com n8n.metapromt.com portal.metapromt.com
    Expiry Date: 2026-04-19 05:04:22+00:00 (VALID: 89 days)
    Certificate Path: /etc/letsencrypt/live/metapromt.com/fullchain.pem
    Private Key Path: /etc/letsencrypt/live/metapromt.com/privkey.pem
  Certificate Name: rocketwork.test-blog.metapromt.com
    Serial Number: 67744b3be4328344a49bc43021f8c58081a
    Key Type: RSA
    Domains: rocketwork.test-blog.metapromt.com
    Expiry Date: 2026-04-19 05:17:55+00:00 (VALID: 89 days)
    Certificate Path: /etc/letsencrypt/live/rocketwork.test-blog.metapromt.com/fullchain.pem
    Private Key Path: /etc/letsencrypt/live/rocketwork.test-blog.metapromt.com/privkey.pem
- - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - -
```

Обновление вручную:

```bash
sudo certbot renew
```

Примечание: по умолчанию certbot настраивает автообновление (timer/cron). Если вы принципиально хотите обновлять **только вручную**, можно отключить systemd timer
>>>SKIPPED, нужно авто-обновление

## 8.3 Если вместо WordPress открывается “Welcome to nginx!”

Это означает, что запрос попал в дефолтный vhost (обычно `/etc/nginx/sites-enabled/default`), а не в WordPress vhost.

1) Найдите, какой конфиг обслуживает домен:

```bash
sudo nginx -T | grep -n "server_name rocketwork.test-blog.metapromt.com" -n
```

2) Создайте отдельный site-конфиг под домен клиента (HTTP часть; certbot добавит HTTPS сам):

```bash
sudo nano /etc/nginx/sites-available/rocketwork.test-blog.metapromt.com
```

```nginx
server {
    listen 80;
    server_name rocketwork.test-blog.metapromt.com;

    root /var/www/rocketwork.test-blog.metapromt.com;
    index index.php index.html;

    location / {
        try_files $uri $uri/ /index.php?$args;
    }

    location ~ \.php$ {
        include snippets/fastcgi-php.conf;
        fastcgi_pass unix:/run/php/php8.1-fpm.sock;
    }

    location ~ /\. {
        deny all;
    }
}
```

3) Включите конфиг и перезагрузите Nginx:

```bash
sudo ln -s /etc/nginx/sites-available/rocketwork.test-blog.metapromt.com /etc/nginx/sites-enabled/
sudo nginx -t
sudo systemctl reload nginx
```
>>>DONE, как я удалил записи по конкретному сайту, все из Default Config Nginx

4) Запустите certbot ещё раз — теперь он применит HTTPS к правильному server block:

```bash
sudo certbot --nginx -d rocketwork.test-blog.metapromt.com
```

```
plegkody@metapromt-vm-ru-1:/var/www/rocketwork.test-blog.metapromt.com$ sudo certbot --nginx -d rocketwork.test-blog.metapromt.com
Saving debug log to /var/log/letsencrypt/letsencrypt.log
Certificate not yet due for renewal

You have an existing certificate that has exactly the same domains or certificate name you requested and isn't close to expiry.
(ref: /etc/letsencrypt/renewal/rocketwork.test-blog.metapromt.com.conf)

What would you like to do?
- - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - -
1: Attempt to reinstall this existing certificate
2: Renew & replace the certificate (may be subject to CA rate limits)
- - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - -
Select the appropriate number [1-2] then [enter] (press 'c' to cancel): 1
Deploying certificate
Successfully deployed certificate for rocketwork.test-blog.metapromt.com to /etc/nginx/sites-enabled/rocketwork.test-blog.metapromt.com
Congratulations! You have successfully enabled HTTPS on https://rocketwork.test-blog.metapromt.com

- - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - -
If you like Certbot, please consider supporting our work by:
 * Donating to ISRG / Let's Encrypt:   https://letsencrypt.org/donate
 * Donating to EFF:                    https://eff.org/donate-le
- - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - -
```

---

# 9) Подключение будущих сервисов (пример: n8n.metapromt.com)

Best practice: каждый новый сервис получает:

- свой DNS `A`/`CNAME`,
- свой `upstream` на localhost,
- отдельный `server_name`,
- (опционально) BasicAuth / allowlist на админки.

Важно: для UI-сервисов типа n8n **не используйте path-prefix** (например, `metapromt.com/n8n/`), если вы явно не настраиваете base path на стороне сервиса. Самый надёжный путь — отдельный поддомен и проксирование **всего** `/`.

Пример Nginx server block (если n8n слушает `127.0.0.1:5678`) и UI открывается по `https://n8n.metapromt.com`:

```nginx
map $http_upgrade $connection_upgrade {
    default upgrade;
    ''      close;
}

upstream metapromt_n8n {
    server 127.0.0.1:5678;
}

server {
    listen 80;
    server_name n8n.metapromt.com;

    location / {
        proxy_pass http://metapromt_n8n;
        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection $connection_upgrade;
    }
}
```

Чтобы n8n корректно генерировал ссылки/редиректы за reverse proxy, задайте внешнюю базовую URL через env (пример; значения под ваш домен):

```bash
export N8N_HOST="n8n.metapromt.com"
export N8N_PROTOCOL="https"
export WEBHOOK_URL="https://n8n.metapromt.com/"
```

---

# 10) Как добавить нового клиента WordPress (повторяем по шаблону)

Например `newco.test-blog.metapromt.com`:

1) DNS: если wildcard `*.test-blog.metapromt.com` уже стоит — ничего не надо
2) Каталог:

```bash
sudo mkdir -p /var/www/newco.test-blog.metapromt.com
```

3) БД + пользователь в MariaDB
4) WordPress в папку:

```bash
sudo rsync -a /tmp/wordpress/ /var/www/newco.test-blog.metapromt.com/
sudo chown -R www-data:www-data /var/www/newco.test-blog.metapromt.com
```

5) `wp-config.php`
6) Wildcard server block (раздел 7) — **уже покрывает новый поддомен** (Nginx не трогаете)
7) SSL: выпустите сертификат на конкретный поддомен (пример):

```bash
sudo certbot --nginx -d newco.test-blog.metapromt.com
```

---

# 11) Почему такой подход хорош на будущее

- каждый WordPress — полностью независим (плагины/темы/обновления не ломают соседей)
- FastAPI и прочие сервисы можно добавлять без влияния на WordPress (и наоборот)
- Nginx остаётся единой точкой входа и контроля (TLS, логи, лимиты, доступы)
- проще “расщеплять” сервисы на разные VM/контейнеры позже (Nginx маршрутизацию не надо менять радикально)

---

# 12) API: автопубликация статей извне (WordPress REST API + Application Passwords)

Да, WordPress можно использовать как “движок публикаций” и **автоматически размещать статьи** из внешнего сервиса через API.

Рекомендуемый вариант для старта (минимум настроек, встроено в WordPress):

- **WordPress REST API**: эндпоинты вида `https://<domain>/wp-json/wp/v2/...`
- **Application Passwords**: встроенная аутентификация (без JWT/OAuth-плагинов)

## 12.1 Что нужно сделать в WordPress (1 раз)

1) **Убедитесь, что сайт работает по HTTPS** (у вас уже настроено через Let’s Encrypt/certbot).
2) Создайте отдельного пользователя под API:
   - WP Admin → **Пользователи → Добавить нового**
   - Роль:
     - **Author** — достаточно для создания/публикации своих записей
     - **Editor** — если нужно редактировать/публиковать чужие записи (обычно не нужно)
   - Рекомендация: не использовать администратора.
3) Создайте **Application Password**:
   - WP Admin → **Пользователи → (ваш API-пользователь) → Профиль**
   - Найдите секцию **Application Passwords**
   - Название: например `external-publisher`
   - Нажмите “Add New Application Password” → **скопируйте пароль** (он показывается один раз)

## 12.2 Базовая проверка: API доступен

Откройте в браузере:

- `https://rocketwork.test-blog.metapromt.com/wp-json/`

Если возвращается JSON — REST API доступен.

## 12.3 Создать статью через API (пример `curl`)

Создать запись-черновик:

```bash
curl -X POST "https://rocketwork.test-blog.metapromt.com/wp-json/wp/v2/posts" ^
  -u "api_user:APPLICATION_PASSWORD" ^
  -H "Content-Type: application/json" ^
  -d "{\"title\":\"Тестовая статья через API\",\"content\":\"<p>Текст статьи</p><h2>Подзаголовок</h2><p>Ещё текст</p>\",\"status\":\"draft\"}"
```

Опубликовать сразу (когда всё проверили):

- замените `"status":"draft"` на `"status":"publish"`

В ответе вернутся поля `id` и `link` — это и есть URL статьи.

## 12.4 (Опционально) Загрузка картинок через API

Эндпоинт:

- `POST https://<domain>/wp-json/wp/v2/media`

Подход (в общих чертах):

1) загрузить файл в media → получить `id` и `source_url`
2) вставить `source_url` в HTML в `content` или назначить как featured image (через `featured_media`)

Для новичка проще начать с ручной загрузки картинок в WP (Медиафайлы → Добавить новый), а автоматизацию медиа добавить позже.

## 12.5 Минимальная безопасность (рекомендуется)

- **Отдельный пользователь под API**, не админ.
- **HTTPS обязательно**.
- Если внешний сервис публикует с фиксированного IP — сделайте allowlist на `/wp-json/`.
- Добавьте rate limit на `/wp-json/` (защита от перебора/шторма запросов).

### 12.5.1 Allowlist по IP на `/wp-json/` (Nginx)

Добавьте в server block нужного домена (пример — разрешаем только ваш IP и localhost):

```nginx
location ^~ /wp-json/ {
    allow 127.0.0.1;
    allow YOUR_PUBLIC_IP;
    deny all;

    try_files $uri $uri/ /index.php?$args;
}
```

### 12.5.2 Rate limit на `/wp-json/` (Nginx)

В `http { ... }` (обычно в `/etc/nginx/nginx.conf`) добавьте:

```nginx
limit_req_zone $binary_remote_addr zone=wp_api:10m rate=5r/s;
```

А в server block домена:

```nginx
location ^~ /wp-json/ {
    limit_req zone=wp_api burst=20 nodelay;
    try_files $uri $uri/ /index.php?$args;
}
```

Примечание: если вы включите allowlist + rate limit, оставьте allowlist “снаружи” (первым), чтобы не ограничивать свой разрешённый IP лишний раз.