# Задание: локальный бэкап контура {{CONTOUR_KEY}}

Это **автономный плановый запуск по расписанию**. Оператора рядом нет: не задавай вопросов, не предлагай варианты, просто выполни задание и отчитайся маркером в конце.

Запуск: {{RUN_STARTED_AT}}

## Цель

Снять снапшот контура `{{CONTOUR_KEY}}`, скачать архивы локально, проверить целостность и убедиться, что серверная копия осталась в постоянном хранилище.

## Шаг 1. Поднять/проверить SSH-канал (обязательно первым)

```
python "C:\Users\plegk\.config\opencode\skill\ssh-channel\channel.py" status {{CONTOUR_KEY}}
```

Если канал `down` или проброс портов не `[UP]` — подними и проверь снова:

```
python "C:\Users\plegk\.config\opencode\skill\ssh-channel\channel.py" ensure {{CONTOUR_KEY}} --headless
```

Без живого канала ни MCP-инструмент бэкапа, ни `ssh` работать не будут (симптом: `ssh: connect to host 127.0.0.2 port 22022: Connection refused`).

## Шаг 2. Снять снапшот на сервере

MCP-инструмент `contour-backup` → `backup_create`:

- `contour_key`: `{{CONTOUR_KEY}}`
- `components`: {{COMPONENTS_JSON}}

**Важно — таймаут MCP не равен ошибке.** Вызов может вернуть `-32001 Request timed out`; при этом удалённый процесс (`pg_dump`, `tar`) продолжает работать и обычно завершается успешно. В этом случае:

- **НЕ вызывай `backup_create` повторно** (получится второй параллельный дамп);
- опрашивай состояние по ssh (короткие команды):

```
ssh -n -o BatchMode=yes -o ConnectTimeout=10 {{CONTOUR_KEY}} "ls -la /tmp/contour_backup/<backup_id>/ 2>/dev/null; pgrep -af 'pg_dump|tar ' | head"
```

Признак готовности: процессов `pg_dump`/`tar` больше нет, а в ответе `backup_create` (`server_store.path`) указан каталог с `manifest.json` и основным архивом.

**Куда попадает снапшот.** Успешный (все компоненты `ok`) снапшот инструмент сам переносит из staging-каталога `/tmp` (там tmpfs/RAM) в постоянное хранилище на диске — его путь придёт в `server_store.path`. Если `server_store.path` в ответе `null` — значит перенос не удался или были ошибки компонентов: это повод для `BACKUP_FAIL`, а не для повторного `backup_create`.

## Шаг 3. Скачать архивы локально

Сначала создай каталоги (иначе `scp` упадёт с `No such file or directory`):

- `{{BACKUP_ROOT}}\<backup_id>\`
- `{{SECRETS_ROOT}}\<backup_id>\`

Источник скачивания — **серверное хранилище**, а не `/tmp`:

1. основной архив → `{{BACKUP_ROOT}}\<backup_id>\<backup_id>.tar.gz`
2. архив секретов → `{{SECRETS_ROOT}}\<backup_id>\<backup_id>__secrets.tar.gz`

MCP-инструмент `backup_fetch` (`remote_path` = `<server_store.path>/<файл>`).

Если `backup_fetch` упал по таймауту — не повторяй скачивание сразу: сравни размер локального файла с серверным (`ls -l`). Совпадает — скачивание фактически завершилось.

Ротация локальных архивов автоматическая: {{RETENTION}} (точная политика — в `retention.policy` ответа `backup_fetch`). Вручную ничего не удаляй.

## Шаг 4. Проверить целостность

- размер локального основного архива == размеру на сервере;
- `tar -tzf <архив>` перечисляет `platform_postgres.dump`, `langfuse_postgres.dump`, `org_files.tar.gz`, `manifest.json` (полный проход tar проверяет CRC);
- локальный архив секретов существует и не пуст.

## Шаг 5. Убедиться в серверной копии

Ничего вручную не удаляй: на сервере действует своя политика хранения — она придёт в `server_store.retention_policy` и применяется автоматически при создании снапшота.

Проверь только, что временный staging-каталог этого запуска не остался в `/tmp` (он должен быть удалён при переносе в хранилище):

```
ssh -n -o BatchMode=yes -o ConnectTimeout=10 {{CONTOUR_KEY}} "ls -d /tmp/contour_backup/<backup_id> 2>/dev/null || echo staging-gone"
```

`staging-gone` — норма. Если каталог остался, запиши это в отчёт как предупреждение (не как провал).

## Чего делать нельзя

- не деплоить, не рестартовать сервисы, не менять данные на проде;
- не трогать git, задачи в портале, конфиги;
- не удалять старые снапшоты ни локально, ни на сервере вручную — ротация автоматическая;
- не перезапускать `backup_create` и не скачивать один и тот же архив дважды.

## Уроки предыдущих запусков (проверено на практике)

- При таймауте `backup_create` в ответе **нет** `backup_id` и `server_store.path`. Идентификатор бери из `ls -la /tmp/contour_backup/` (каталог вида `backup-<contour>-<env>-<ISO>__<hash>`). После успешного переноса staging исчезает, а копия лежит в `/srv/metapromt/backups/contour/<backup_id>/` — если путь неизвестен, найди его: `find /srv/metapromt/backups -maxdepth 3 -type d -name '<backup_id>'`.
- Перед отчётом всегда читай `manifest.json` из хранилища (`totals.components_failed` должно быть `0`) — это единственное подтверждение, что все компоненты `ok`.
- Таймаут `backup_fetch` на основном архиве (~2.7 ГБ) оставляет частично записанный локальный файл, который продолжает расти в фоне. Не перекачивай: подожди ~30 с и сравни `(Get-Item $f).Length` с серверным `ls -l`.
- **Никогда не запускай локальные помощники `_resume_snapshot.py` / `_finish_snapshot.py`, пока исходный `backup_create` может ещё работать.** Наблюдалось 03.11.2026: помощник начал упаковку в тот момент, когда MCP-задание ещё дописывало архив, — в постоянное хранилище попал битый файл (совпадает по размеру с серверным, но `gzip -t` даёт `invalid compressed data`, распаковывается лишь ~24 %). Компоненты к этому моменту уже удалены из staging, поэтому починить архив нечем.
- **Таймаут `backup_create` — ещё не провал: снапшот можно доделать помощником.** Если ответ оборвался по `-32001`, дождись, пока `pgrep -af 'pg_dump|tar '` не покажет ни одного процесса и размеры артефактов в `/tmp/contour_backup/<id>/` перестанут меняться (`stat -c '%n %s %Y'` с интервалом ~30 с). После этого запусти `_resume_snapshot.py <backup_id>` — он лежит в этом репозитории: `D:\DEV\metapromt_infra\tools\backup\_resume_snapshot.py` (интерпретатор `be\venv\Scripts\python.exe`, и обязательно `set PYTHONPATH=D:\DEV\platform\be` — одного рабочего каталога `D:\DEV\platform\be` НЕ достаточно: при запуске файла в `sys.path[0]` попадает каталог скрипта, а не CWD, и помощник падает с `ModuleNotFoundError: No module named 'src'`; проверено 14.11.2026, рабочая форма: `cmd /c "set PYTHONPATH=D:\DEV\platform\be&& cd /d "D:\DEV\platform\be" && venv\Scripts\python.exe "...\_resume_snapshot.py" <id> > "<log>" 2>&1 < NUL"`): он до-снимет отсутствующие компоненты, соберёт `manifest.json`, упакует архивы, перенесёт их в постоянное хранилище и запишет запуск в локальный реестр. Это не повторный `backup_create` — второго параллельного дампа не будет. Проверено 13.11.2026: 4/4 компонента `ok`, архив 2 734 414 672 байт, `gzip -t` и `tar -tzf` в порядке.
- **Таймаут MCP убивает всю оркестрацию, а не только ожидание ответа.** 14.11.2026: `backup_create` оборвался по `-32001`, `pg_dump` и `tar` на сервере благополучно доснялись, но `manifest.json` и упаковка **не появились вовсе** — в staging остались только три артефакта компонентов, а `env_files` не снимался. Признак незавершённого снапшота: процессов нет, размеры стабильны, но в каталоге нет `manifest.json` и `<backup_id>.tar.gz`. В этом случае (и только в нём) помощник обязателен — сам инструмент не возобновляется. Помощник идемпотентен: готовые артефакты он переиспользует по `test -s`, повторный дамп не делает.
- **Помощник `_resume_snapshot.py` запускай отсоединённо и с `stdin` от `NUL`.** Наблюдалось 14.11.2026: помощник, запущенный через `Invoke-CimMethod Win32_Process Create` с `cmd /c "... > log 2>&1"` без перенаправления stdin, падал на первом же `stat -c%s` с `subprocess.TimeoutExpired: ... timed out after 120 seconds` — внутренний `ssh` (без `-n`) наследовал невалидный stdin отсоединённого процесса и висел до таймаута, хотя ручной `ssh -n` в тот же момент отвечал за 0.6 с. Рабочая форма запуска: добавить `< NUL` в конец командной строки (`cmd /c "... > "<log>" 2>&1 < NUL"`); повторный запуск после падения безопасен — помощник идемпотентен и просто пересчитывает уже готовые артефакты.
- **Перед скачиванием всегда проверяй целостность архива на сервере**, а не только его размер:
  `cd /srv/metapromt/backups/contour/<id> && gzip -t <id>.tar.gz && tar -tzf <id>.tar.gz`
  (ожидаются `platform_postgres.dump`, `langfuse_postgres.dump`, `org_files.tar.gz`, `manifest.json`). Если архив битый — снапшот непригоден: staging уже пуст, повторная упаковка невозможна, и единственный корректный выход — один новый `backup_create` (только убедившись, что ни один `pg_dump`/`tar` не работает), а не возня с битым архивом.
- **Нестабильный SSH-канал (`client_loop: send disconnect: Connection reset`) убивает и `backup_create`, и помощника: тогда снимай компоненты отсоединённо на сервере.** Наблюдалось 17.11.2026: канал упал посреди `pg_dump` (ответ `-32001`, staging пуст, процессов нет), после чего упал повторно уже во время `_resume_snapshot.py` (4/4 компонента `failed` с `Connection reset` / `Connection refused`). Рабочий обход: `channel.py ensure metapromt-prod --headless`, затем залить в `/tmp` bash-скрипт (base64 через `ssh` + `base64 -d`, LF) и запустить его отсоединённо: `setsid nohup bash /tmp/<script> > /tmp/<log> 2>&1 < /dev/null &`. Скрипт снимает все четыре артефакта теми же командами, что `build_capture_plan`: `docker exec metapromt-age-prod pg_dump -U metapromt -d metapromt -Fc -f /tmp/platform_postgres.dump` + `docker cp` + `rm -f` в контейнере; то же для `mp-prod-langfuse-postgres-1` (`-U langfuse -d langfuse`); `tar -C /srv/metapromt/storage -czf <staging>/org_files.tar.gz organizations`; `tar -czf <staging>/env_files.tar.gz /srv/metapromt/repos/metapromt_platform/be/.env`. Отсоединённый процесс переживает обрыв туннеля; после `DONE` в логе (процессов нет, размеры стабильны) помощник видит артефакты по `test -s` и выполняет только checksums/manifest/упаковку/перенос в хранилище. **Осторожно:** если `pg_dump` оборвался посреди записи, в staging остаётся неполный `.dump`, а помощник переиспользует его по `test -s` — такой файл надо удалить до запуска помощника, ориентируясь на нормальные размеры (platform ≈ 339 МБ, langfuse ≈ 3 МБ, org_files ≈ 2.45 ГБ, env_files ≈ 1.2 КБ). Сам `ssh`-вызов, запускающий скрипт, может не вернуть EOF — оборачивай его в `timeout` и не жди, проверяй по логу.
- **Размер архива сравнивай с `ls -l` на сервере, а не с `manifest.totals.size_bytes`.** `totals.size_bytes` — суммарный размер несжатых артефактов компонентов (проверено 16.11.2026: `totals.size_bytes` = 2 753 667 158, а `<backup_id>.tar.gz` = 2 749 884 690, т.к. `.dump`/`org_files.tar.gz` упаковываются в общий tar.gz). Сравнение с `totals` даёт ложный `download_mismatch`. Эталон — размер файла архива в `/srv/metapromt/backups/contour/<backup_id>/`.

## Отчёт (последняя строка обязательна)

Последней строкой ответа выведи ровно один маркер, без markdown и без пояснений вокруг:

```
BACKUP_OK <backup_id> <размер основного архива в байтах>
```

или

```
BACKUP_FAIL <короткая причина: например channel_down, component_failed, store_promotion_failed, download_mismatch>
```
