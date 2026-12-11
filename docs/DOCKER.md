# Управление Docker

[Основной Compose](../compose.yml) запускает PostgreSQL 18, backend, frontend, Nginx и процесс бота. Бот остаётся в режиме ожидания при `BOT_ENABLED=false`. Backend и бот используют один Python-образ.

Этот раздел про локальный Compose. В production проект `lovrenta` использует [внешний TLS и проверенные образы по digest](deployment.md). Nginx контейнера публикует только loopback HTTP. Не пересобирайте production на сервере и применяйте миграции через выпуск, а не через restart. Для проверки конфигурации внутри production Nginx используйте `nginx -t -c /etc/nginx/production.conf`.

## Сборка и запуск

Из корня репозитория, после подготовки `.env` по [шаблону](../.env.example):

```bash
docker compose config --quiet
docker compose build backend frontend nginx
docker compose build --no-cache backend frontend nginx
docker compose up -d --wait

docker compose --env-file .env up -d --no-deps --force-recreate --wait backend bot frontend nginx
docker compose exec -T backend printenv AUTH_ORIGINS

docker compose ps
curl --fail http://127.0.0.1:8077/healthz
curl --fail http://127.0.0.1:8077/api/ready
```

Проверки образов можно собрать отдельными целями Dockerfile.

```bash
docker build --target quality -f apps/backend/Dockerfile -t svidanie-python:quality .
docker build --target quality -t svidanie-frontend:quality apps/frontend
```

## Повседневные операции

```bash
docker compose logs --tail=100 postgres backend bot frontend nginx
docker compose logs -f --tail=50 backend bot nginx
docker compose restart frontend
docker compose exec nginx nginx -t
docker compose exec nginx nginx -s reload
docker compose stop
docker compose up -d --wait
```

`restart` использует прежний образ и конфигурацию.

### После изменения .env

```bash
docker compose --env-file .env config --quiet
docker compose --env-file .env up -d --no-deps --force-recreate --wait backend bot frontend nginx
docker compose ps
```

Для уже запущенного проекта эта команда применяет изменения `.env` (в том числе новый адрес ngrok), не перезапуская PostgreSQL и не удаляя тома. Проверить фактические адреса в контейнерах:

```bash
docker compose exec -T backend printenv AUTH_ORIGINS
docker compose exec -T bot printenv TELEGRAM_WEBAPP_URL
```

Пересборка образов для переменных окружения основного Compose не требуется. Изменение пароля PostgreSQL в `.env` не изменяет пароль уже существующей роли в базе.

### После изменения исходников

```bash
docker compose up -d --build --wait
docker compose ps
```

Для одновременного обновления исходников и `.env`: `docker compose up -d --build --force-recreate --wait`.

Команда `docker compose down` убирает контейнеры и сеть, сохраняя именованные тома. Флаг `-v` применяйте только к одноразовому тестовому проекту с подтверждённым владельцем.

Конфигурация маршрутизации `infrastructure/nginx/default.conf` входит в образ Nginx. После её изменения пересоберите и замените контейнер командой `docker compose up -d --build --wait nginx`.

## Схема PostgreSQL

Backend применяет миграции при старте. При уже работающем проекте проверьте состояние:

```bash
docker compose exec -T backend alembic current
docker compose exec -T backend alembic heads
docker compose exec -T backend alembic check
```

В режиме обслуживания остановите backend и bot перед ручным применением миграций.

```bash
docker compose stop backend bot
docker compose run --rm --no-deps --entrypoint alembic backend upgrade head
docker compose up -d --wait backend bot
```

[Ревизии и откат](database.md)

## Резервное копирование

Пример для локального проекта `svidanie`, Python 3.13 и каталога вне исходников.

```bash
docker compose stop backend bot
python scripts/ops/backup.py create --project svidanie --destination /srv/backups/lovrenta
docker compose up -d --wait backend bot
python scripts/ops/backup.py verify <каталог-копии>
python scripts/ops/restore_drill.py <каталог-копии> --backend-image svidanie-python:local --upgrade
```

Восстановление для проверки идёт в отдельный контейнер и отдельный том. Порядок обновления и требования к хранилищу описаны в [руководстве по копиям](data-and-backups.md). Для сервера добавляйте параметры файлов и проекта из [инструкции развёртывания](deployment.md) к каждой команде Compose.
