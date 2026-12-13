# Раскладка хранилища на `metapromt-vm-ru-1` (SSD vs HDD)

> Настроено **01.09.2026** на production VM `metapromt.com` (84.252.143.236).
> Единый источник правды по тому, **где лежат файлы платформы** и **что на каком диске хранится**.

## 1. Диски

| Устройство | Тип | Размер | Точка монтирования | Назначение |
|---|---|---|---|---|
| `/dev/vda` (vda1) | SSD | 80G (увеличено с 40G 26.09.2026) | `/` | Система, код, Docker-образы и тома |
| `/dev/vdb` (vdb1) | HDD | 80G | `/srv/metapromt/storage` | **Выделенное хранилище платформы** (файлы организаций, бэкапы, pg_dump) |

Правило: **SSD — для того, что требует скорости** (код, Docker, кэш Crawl4AI, бинарники Playwright). **HDD — для «долгих» данных** (бэкапы, загрузки, файлы организаций), которые нечувствительны к скорости.

## 2. Структура выделенного хранилища (HDD)

```
/srv/metapromt/storage/              ← HDD (vdb1), ext4
├── data/                            ← общее, не по организациям
│   └── postgres-backups/            ← ежедневные pg_dump (metapromt + n8n), владелец root
└── organizations/                   ← по организациям, владелец www-data:www-data
    ├── <org_folder>/
    │   ├── files/                   ← файлы организации (FILE_STORAGE_BASE_DIR)
    │   └── backups/                 ← бэкапы-экспорты организации (BACKUP_STORAGE_BASE_DIR)
    └── ...
```

`<org_folder>` — сегмент каталога организации (короткое имя/short_name, санитизированное), тот же, что использует `FileRepository` и `OrganizationBackupService`.

## 3. Переменные окружения (`be/.env`)

| Переменная | Значение (production) | Что хранит |
|---|---|---|
| `FILE_STORAGE_BASE_DIR` | `/srv/metapromt/storage/organizations` | Загрузки, inline-картинки документов, экспорты, файлы чатов |
| `BACKUP_STORAGE_BASE_DIR` | `/srv/metapromt/storage/organizations` | Каталоги бэкапов организаций (`<org>/backups/<backup_id>/`) |
| `CRAWL4_AI_BASE_DIRECTORY` | `/srv/metapromt/platform_data` | Кэш Crawl4AI (остаётся на SSD) |
| `PLAYWRIGHT_BROWSERS_PATH` | `/srv/metapromt/platform_data/playwright_browsers` | Бинарники Playwright (остаются на SSD) |

Права:
- `FILE_STORAGE_BASE_DIR` и `BACKUP_STORAGE_BASE_DIR` указывают на один корень `organizations/` — бэкенд пишет и файлы, и бэкапы в один каталог организации (подкаталоги `files/` и `backups/`).
- Каталог `organizations/` принадлежит `www-data:www-data` (бэкенд `metapromt-api`/`metapromt-worker` работают от `www-data`).

## 4. pg_dump (ежедневные бэкапы БД)

Скрипты `backup-postgres.sh` и `backup-n8n.sh` (cron, `0 3 * * *` и `20 3 * * *`) пишут в:

```
/srv/metapromt/storage/data/postgres-backups/
```

`BACKUP_DIR` в скриптах уже указывает на HDD. Владелец каталога — `root` (cron исполняется от root). Retention: `metapromt` — 30 дней, `n8n` — 7 дней (встроено в скрипты через `find -mtime`).

## 5. Bootstrap для новой VM (разовая настройка)

### 5.1 Подготовить HDD

```bash
# разметка + файловая система + монтирование
sudo parted -s /dev/vdb mklabel gpt mkpart primary ext4 0% 100%
sudo mkfs.ext4 -L metapromt-storage /dev/vdb1
sudo mkdir -p /srv/metapromt/storage
sudo mount /dev/vdb1 /srv/metapromt/storage

# fstab (по UUID — узнайте свой через sudo blkid /dev/vdb1)
echo 'UUID=<uuid-vdb1> /srv/metapromt/storage ext4 defaults,nofail 0 2' | sudo tee -a /etc/fstab
sudo findmnt --verify && sudo mount -a
```

### 5.2 Создать структуру и права

```bash
sudo mkdir -p /srv/metapromt/storage/data/postgres-backups /srv/metapromt/storage/organizations
sudo chown www-data:www-data /srv/metapromt/storage/organizations
```

### 5.3 Задать переменные в `be/.env`

```env
FILE_STORAGE_BASE_DIR="/srv/metapromt/storage/organizations"
BACKUP_STORAGE_BASE_DIR="/srv/metapromt/storage/organizations"
```

После правки `.env` — `sudo systemctl restart metapromt-api metapromt-worker`.

### 5.4 Указать pg_dump на HDD

В `/usr/local/bin/backup-postgres.sh` и `/usr/local/bin/backup-n8n.sh`:

```bash
BACKUP_DIR="/srv/metapromt/storage/data/postgres-backups"
```

## 6. Увеличение SSD-диска в Yandex Cloud (growpart + resize2fs)

Когда размер диска `vda` увеличен в консоли Yandex Cloud, **не нужны ни перезагрузка, ни ожидание**: гипервизор отражает новый размер сразу (virtio), и ОС видит свободное место как незанятое пространство сразу после `vda1`. Остаётся дорастить раздел и файловую систему онлайн:

```bash
# Проверить, что свободное место уже видно
sudo parted /dev/vda print free

# Расширить раздел на всё свободное место (growpart из cloud-guest-utils)
sudo growpart /dev/vda 1

# Расширить ext4 на весь раздел (online-резaйз, без остановки сервисов)
sudo resize2fs /dev/vda1
```

Проверка: `df -h /` должен показать новый размер (например `77G` вместо `39G`), а `Use%` упасть.

**Проверено 26.09.2026**: увеличение `vda` с 40G до 80G через `growpart` + `resize2fs` прошло онлайн, `/` вырос до 77G, занятость упала с 91% до 45%. Оба инструмента уже установлены на VM.

> Замечание: оба диска (`vda`, `vdb`) в `lsblk` показывают `ROTA=1` — это артефакт virtio-виртуализации, а не признак реального HDD. Реальное разделение SSD/HDD задаётся в панели Yandex Cloud.

## 7. Что НЕ переносим на HDD (остаётся на SSD)

- Код и venv: `/srv/metapromt/repos/`
- Docker-образы и тома: `/var/lib/docker/`
- Кэш Crawl4AI: `/srv/metapromt/platform_data/.crawl4ai`
- Браузеры Playwright: `/srv/metapromt/platform_data/playwright_browsers`
- `be/data/` в checkout — только seed/test fixtures (`goldenset`, `org_4/evals`, `test_data`); runtime-данные туда не пишутся.

## 8. Внешние бэкапы (Yandex Cloud)

Помимо локальных копий на HDD, сервер покрыт внешним бэкапом (Yandex Cloud). **Обязательно убедиться, что в область внешнего бэкапа входит** `/srv/metapromt/storage/` (org-файлы, org-бэкапы, pg_dump) — этот путь появился 01.09.2026 и раньше в бэкап не входил, так как HDD не был смонтирован.

## 9. См. также

- `metapromt_infra: servers/_archive/metapromt-vm-ru-1/docs/backend_env_permissions_and_migrations.md` — права `www-data`, `FILE_STORAGE_BASE_DIR`, миграции.
- `metapromt_infra: servers/_archive/metapromt-vm-ru-1/docs/full_bootstrap_runbook.md` — полное развёртывание VM.
- `docs/dev/organization_backups.md` — экспорт/импорт бэкапов организаций.
