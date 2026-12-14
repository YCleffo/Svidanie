# Управление Docker

[Основной Compose](../compose.yml) запускает PostgreSQL 18, backend, frontend, Nginx и бота. Backend и бот используют общий Python-образ. При `BOT_ENABLED=false` бот остаётся в режиме ожидания.

## Production

### Подключение к серверу

```powershell
ssh -i "$env:USERPROFILE\.ssh\id_ed25519" Yurchik_Developer@5.63.159.107
```

### Настройка команды управления

Выполняется один раз после подключения к серверу:

```bash
cd /opt/lovrenta

sed -i '/^alias lovrenta=/d' ~/.bashrc

cat >> ~/.bashrc <<'EOF'
alias lovrenta='sudo docker compose --project-name lovrenta --project-directory /opt/lovrenta --env-file /srv/lovrenta/production.env -f /opt/lovrenta/compose.yml -f /opt/lovrenta/compose.production.yml'
EOF

source ~/.bashrc

lovrenta config --quiet
lovrenta ps
```

Production использует защищённый файл `/srv/lovrenta/production.env` и два файла Compose. Для доступа к конфигурации необходим `sudo`. Создавать `.env` в корне репозитория не требуется.

### Обновление исходников

```bash
cd /opt/lovrenta
git pull --ff-only origin main
lovrenta ps
```

Обновление контейнеров выполняется через CI/CD с проверенными образами по digest согласно [инструкции развёртывания](deployment.md). Не пересобирайте production на сервере.

### Повседневные операции

```bash
# Состояние контейнеров
lovrenta ps

# Журналы
lovrenta logs --tail=100
lovrenta logs -f --tail=50 backend bot nginx

# Перезапуск отдельных сервисов
lovrenta restart backend
lovrenta restart bot
lovrenta restart frontend
lovrenta restart nginx

# Запуск проекта
lovrenta up -d --no-build --wait

# Остановка проекта
lovrenta stop

# Использование ресурсов
docker stats --no-stream
docker system df
df -h
```

### Изменение переменных окружения

Создание резервной копии и редактирование:

```bash
sudo cp -a /srv/lovrenta/production.env \
  /srv/lovrenta/production.env.bak.$(date +%Y%m%d-%H%M%S)

sudoedit /srv/lovrenta/production.env
```

Применение изменений:

```bash
lovrenta config --quiet && \
lovrenta up -d --no-build --no-deps --force-recreate --wait backend bot frontend nginx

lovrenta ps
```

Проверка переменных:

```bash
lovrenta exec -T backend printenv AUTH_ORIGINS
lovrenta exec -T bot printenv TELEGRAM_WEBAPP_URL
```

Пересоздание прикладных контейнеров применяет новые переменные без перезапуска PostgreSQL и удаления томов. Обычный `restart` не применяет изменения окружения.

Изменение `POSTGRES_PASSWORD` не меняет пароль существующей роли PostgreSQL.

### Проверка Nginx

```bash
lovrenta exec -T nginx nginx -t -c /etc/nginx/production.conf && \
lovrenta exec -T nginx nginx -s reload -c /etc/nginx/production.conf
```

Проверка доступности:

```bash
curl --fail http://127.0.0.1:8077/healthz
curl --fail http://127.0.0.1:8077/api/ready
```

Production использует внешний TLS. Контейнер Nginx публикует только loopback HTTP.

### Проверка миграций

```bash
lovrenta exec -T backend alembic current
lovrenta exec -T backend alembic heads
lovrenta exec -T backend alembic check
```

Production-миграции применяются через выпуск приложения, а не через `restart`.

## Локальная разработка

### Сборка и запуск

Подготовьте `.env` по [шаблону](../.env.example).

```bash
docker compose config --quiet && \
docker compose up -d --build --wait

docker compose ps
```

Полная пересборка при необходимости:

```bash
docker compose build --no-cache backend frontend nginx && \
docker compose up -d --wait
```

### После изменения `.env`

```bash
docker compose config --quiet && \
docker compose up -d --no-deps --force-recreate --wait backend bot frontend nginx
```

### После изменения исходников

```bash
docker compose up -d --build --wait
```

### Проверка образов

```bash
docker build --target quality -f apps/backend/Dockerfile -t svidanie-python:quality .
docker build --target quality -t svidanie-frontend:quality apps/frontend
```

### Ручное применение миграций

```bash
docker compose stop backend bot
docker compose run --rm --no-deps --entrypoint alembic backend upgrade head && \
docker compose up -d --wait backend bot
```

## Резервное копирование

Пример для локального проекта `svidanie` и Python 3.13:

```bash
docker compose stop backend bot
python scripts/ops/backup.py create --project svidanie --destination /srv/backups/lovrenta
docker compose up -d --wait backend bot
```

Проверка и тестовое восстановление:

```bash
python scripts/ops/backup.py verify <каталог-копии>
python scripts/ops/restore_drill.py <каталог-копии> --backend-image svidanie-python:local --upgrade
```

Для production используйте [руководство по резервному копированию](data-and-backups.md).

## Безопасность

- Не используйте `down -v` на production.
- Не удаляйте тома `lovrenta_postgres_data` и `lovrenta_media_data`.
- Не добавляйте файлы окружения в Git.
- Не используйте `git clean -fdx` на production.
- Не пересобирайте production-образы вручную.
- Не ослабляйте права доступа к `production.env`.
- Перед миграциями и изменением секретов создавайте резервные копии.

## Связанные документы

- [Развёртывание](deployment.md)
- [База данных и миграции](database.md)
- [Резервное копирование](data-and-backups.md)
- [Production Compose](../compose.production.yml)
- [Шаблон production-окружения](../infrastructure/production.env.example)