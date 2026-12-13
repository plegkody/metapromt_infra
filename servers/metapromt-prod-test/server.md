# Карточка сервера — metapromt-prod-test (test-контур на прод-сервере)

> Единый источник правды об этом контуре. **Перед любой операцией читай этот файл.**
> После изменений — дополняй «Журнал изменений».
>
> **Это действующий test-контур, а не устаревший сервер и не архив.** Он развёрнут **на том же
> VPS**, что и прод (`metapromt-prod`), с изоляцией портов/контейнеров/БД. Registry key
> `metapromt-prod-test` (aliases: `prod_test`, `metapromt.test`), ssh alias `smartape-1`.
> Адрес и все параметры — из `~/.config/opencode/servers.yaml` (ключ `metapromt-prod-test`).

## 1. Общая информация

| Параметр | Значение |
|---|---|
| Алиас в репозитории | `metapromt-prod-test` |
| Registry key | `metapromt-prod-test` (aliases: `prod_test`, `metapromt.test`) |
| Хост | тот же VPS, что `metapromt-prod` (ssh `smartape-1`) |
| Деплой | `deployable: true`; часть контуров `metapromt-prod-test` |
| Портал | `{{metapromt-prod-test.portal}}` |
| Langfuse | `{{metapromt-prod-test.langfuse}}` |
| n8n | `{{metapromt-prod-test.n8n}}` |
| Репозиторий | `/srv/metapromt/repos/metapromt_platform_test` |
| Backend | systemd `metapromt-api-test`, `127.0.0.1:8001` |
| UI | `/var/www/portal.test.metapromt.ru` |
| БД | контейнер `metapromt-age-test`, порт `5456`, схема `metapromt_test`, БД `metapromt` |
| Langfuse-БД | контейнер `mp-test-langfuse-postgres-1` |
| Бэкапы контура | `/srv/metapromt/test/backups/contour` |
| Журнал изменений инфраструктуры | задача #1797 на `https://portal.metapromt.ru` |

## 2. Документация

- Развёртывание контура (prod+test, порты): `servers/metapromt-smartape-1/docs/contours_and_ports.md`.
- Postgres+AGE для test-контура: `docs/postgres_age_setup.md` (этот каталог).
- Карточка хоста-владельца и общий журнал: `servers/metapromt-smartape-1/server.md`.
- Безопасность и доступы: `servers/metapromt-smartape-1/docs/security.md`,
  `servers/metapromt-smartape-1/docs/team_access_policy.md`.

## 3. Журнал изменений

| Дата/время (MSK) | Кто | Пользователь | Что изменилось |
|---|---|---|---|
| 10.10.2026 ~21:40 | агент | локально (репо) | Заведена карточка test-контура; перенесён документ `prod_test_vm/postgres_age_setup.md` из `platform/docs/infra` в `docs/`. |
| 13.12.2026 | агент | локально (репо) | Карточка приведена к актуальному состоянию: зафиксировано, что контур действующий (не архив), параметры сверены с реестром, добавлены ссылки на документы хоста; исправлена ошибочная ссылка на несуществующий `docs/nginx_and_wp.md`. |
