# Укрепление сервера по памяти: swap + лимиты MemoryHigh/MemoryMax (25.09.2026)

> Связано с задачей **#273** «Предотвратить перегрузку сервера при обработке больших списков товаров агентом».
> Инциденты: `incident_2026_09_21_cpu_wedge.md`, `incident_2026_09_24_cpu_wedge.md`.
> Выполнено на сервере `metapromt-vm-ru-1` (`metapromt.com`, 84.252.143.236) 25.09.2026.

## TL;DR

Причина «спирали смерти» (uvicorn → journald → rsyslog → Postgres) — обработка большого списка
товаров поисковым агентом на машине 2 vCPU / 7.8 GiB RAM **без swap и без лимитов памяти** на
процессы. В этой итерации добавлены:

1. **Swap 4 GiB** — подушка против OOM (раньше `Swap: 0B`).
2. **`MemoryHigh`/`MemoryMax`** на оба backend-процесса (веб-тир и воркер-тир).

## Архитектура процессов (прояснено)

| systemd-юнит | Роль | Запуск | Стейт-состояние (после лимитов) |
|---|---|---|---|
| `metapromt-api.service` | FastAPI веб-тир | `uvicorn --workers 3` (через drop-in `split.conf`) | ~660 MB cgroup |
| `metapromt-worker.service` | Фоновый воркер (RetailCRM WS + outbound + планировщик) | `python -m src.worker_main` | ~315 MB |

Это **два отдельных systemd-юнита**, поэтому лимиты памяти вешаются на оба.

## Что сделано

### 1. Swap

```bash
sudo fallocate -l 4G /swapfile && sudo chmod 600 /swapfile
sudo mkswap /swapfile && sudo swapon /swapfile
echo '/swapfile none swap sw 0 0' | sudo tee -a /etc/fstab
echo 'vm.swappiness=10' | sudo tee -a /etc/sysctl.conf
sudo sysctl vm.swappiness=10
```

Результат: `swapon --show` → `/swapfile file 4G`; `free -h` → `Swap: 4.0Gi`. Настройка переживает ребут
(строка в `/etc/fstab`). `swappiness=10` — swap задействуется только при реальной нехватке памяти.

### 2. Лимиты памяти (systemd drop-in)

Drop-in `memory.conf` (не трогает основной unit и `split.conf`):

- `/etc/systemd/system/metapromt-api.service.d/memory.conf`:
  ```
  [Service]
  MemoryHigh=2.0G
  MemoryMax=3.0G
  ```
- `/etc/systemd/system/metapromt-worker.service.d/memory.conf`:
  ```
  [Service]
  MemoryHigh=1.0G
  MemoryMax=1.5G
  ```

После изменения: `sudo systemctl daemon-reload && sudo systemctl restart metapromt-worker metapromt-api`.

| Юнит | MemoryHigh (мягкий порог) | MemoryMax (жёсткий потолок) |
|---|---|---|
| `metapromt-api` | 2.0 GiB | 3.0 GiB |
| `metapromt-worker` | 1.0 GiB | 1.5 GiB |

Семантика:
- **`MemoryHigh`** — при пересечении cgroup начинает троттлить/реклаймить память (не убивает процесс).
- **`MemoryMax`** — при пересечении ядро OOM-убивает **только этот cgroup**, а не весь хост;
  `Restart=always` автоматически поднимает сервис. Это защищает остальные сервисы (Postgres, Langfuse, nginx).

### Обоснование значений

Замеры (25.09.2026, спокойное состояние):

- Всего RAM **7.8 GiB**, swap был **0 B**.
- Docker (Langfuse стек + n8n + `metapromt-age` Postgres) ~3.1 GiB.
- `metapromt-api` cgroup ~660 MB, `metapromt-worker` ~315 MB.
- Свободно ~3.9 GiB.

Значения выбраны «стеди-состояние + запас»:
- веб-тир: `MemoryHigh` = 2 GiB (запас ~1.4 GiB на один большой поиск до троттлинга), `MemoryMax` = 3 GiB (жёсткий стоп до OOM хоста);
- воркер-тир легче — 1.0 / 1.5 GiB.

> **Эти значения — стартовые.** План: снять пик `MemoryCurrent` на реальном «большом» поиске
> (через сервер нагрузочного тестирования — отдельная задача) и скорректировать:
> `MemoryHigh ≈ пик × 1.3`, `MemoryMax ≈ пик × 2`.

## Программные меры (код, задача #273)

Параллельно с инфраструктурой реализованы в коде (не требуют этих лимитов, но дополняют их):

- **Гард «большой список > 5 позиций»** — детерминированная передача менеджеру (диспетчерный механизм).
- **In-loop замер памяти** в цикле агента v2 — обрыв + автоотключение агента при превышении RSS.
- **Семафор конкурентности поиска** (`AGENT_MAX_CONCURRENT_SEARCHES`, default 3).
- **SKU-пресёрч**: `candidate_pool` срезан 20 000 → 2 000.

## Как проверить

```bash
# swap активен
ssh plegkody@metapromt.com "swapon --show; free -h"

# лимиты применены
ssh plegkody@metapromt.com "systemctl show metapromt-api -p MemoryCurrent,MemoryHigh,MemoryMax; systemctl show metapromt-worker -p MemoryCurrent,MemoryHigh,MemoryMax"

# health
ssh plegkody@metapromt.com "curl -fsS http://127.0.0.1:8000/health"
```

## Откат (если лимиты окажутся слишком жёсткими)

```bash
ssh plegkody@metapromt.com "sudo rm /etc/systemd/system/metapromt-api.service.d/memory.conf /etc/systemd/system/metapromt-worker.service.d/memory.conf && sudo systemctl daemon-reload && sudo systemctl restart metapromt-api metapromt-worker"
```
