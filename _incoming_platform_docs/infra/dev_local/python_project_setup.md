Соберу короткую “сквозную” инструкцию под Windows 11: Python 3.11 через `py`, venv, установка зависимостей, запуск Postgres+AGE в Docker, настройка `be/.env`, запуск backend и (при необходимости) `pytest`. Сначала посмотрю, что сейчас в `docs/dev/python_project_setup.md`.

[1 tool called]

### Краткая инструкция: локальная среда (Windows 11)

#### 1) Python 3.11 + venv (backend)
В `D:\DEV\platform\be`:

```powershell
py install 3.11
py -3.11 -m venv venv
.\venv\Scripts\python.exe -m pip install -U pip
.\venv\Scripts\python.exe -m pip install -r requirements.txt
```

Если PowerShell блокирует activation (`Activate.ps1`), просто **не активируйте venv**, а используйте `.\venv\Scripts\python.exe ...` как выше.  
(Либо один раз: `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`.)

#### 2) Postgres + Apache AGE (Docker Desktop)
В `D:\DEV\platform\.local\postgres_age` (как в доке):

```powershell
docker compose up -d
docker ps
docker logs --tail=200 platform-age
```

Если контейнер “Restarting” после правок/обновлений:

```powershell
docker compose down -v
docker compose up -d
```

#### 3) Настроить `be/.env`
В `D:\DEV\platform\be\.env` выставить `POSTGRES_CONNECTION_STRING`, например:

`postgresql://plegkody:<password>@127.0.0.1:5455/platform`

#### 4) Запуск backend
Из `D:\DEV\platform\be`:

```powershell
.\venv\Scripts\python.exe -m uvicorn src.api.main:app --reload --port 8000
```

(Если у вас другой entrypoint, используйте тот модуль, который принят в `be/src/api/`.)

#### 5) Тесты (pytest)
Запуск из `D:\DEV\platform\be`:

```powershell
.\venv\Scripts\python.exe -m pytest -q -m "not integration"
```