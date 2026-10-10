# Карточка сервера — metapromt-prod-test (test-контур на прод-сервере)

> Единый источник правды об этом контуре. **Перед любой операцией читай этот файл.**
> После изменений — дополняй «Журнал изменений».
>
> Test-контур развёрнут **на том же VPS**, что и прод (`metapromt-prod`), с изоляцией
> портов/контейнеров/БД. Registry key `metapromt-prod-test` (aliases: `prod_test`,
> `metapromt.test`), ssh alias `smartape-1`. Адрес — из `~/.config/opencode/servers.yaml`.

## 1. Общая информация

| Параметр | Значение |
|---|---|
| Алиас в репозитории | `metapromt-prod-test` |
| Registry key | `metapromt-prod-test` (aliases: `prod_test`, `metapromt.test`) |
| Хост | тот же VPS, что `metapromt-prod` (ssh `smartape-1`) |
| Портал | `{{metapromt-prod-test.portal}}` |
| Langfuse | `{{metapromt-prod-test.langfuse}}` |
| n8n | `{{metapromt-prod-test.n8n}}` |
| Backend | systemd `metapromt-api-test`, `127.0.0.1:8001` |
| БД | контейнер `metapromt-age-test`, схема `metapromt_test` |

## 2. Документация

- Развёртывание контура (prod+test, порты): `servers/metapromt-smartape-1/docs/contours_and_ports.md`.
- Postgres+AGE для test-контура: `docs/postgres_age_setup.md`.

## 3. Журнал изменений

| Дата/время (MSK) | Кто | Пользователь | Что изменилось |
|---|---|---|---|
| 10.10.2026 ~21:40 | агент | локально (репо) | Заведена карточка test-контура; перенесён документ `prod_test_vm/postgres_age_setup.md` из `platform/docs/infra` в `docs/`. |
