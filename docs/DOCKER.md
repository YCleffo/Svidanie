# Управление Docker

[Основной Compose](../compose.yml) запускает PostgreSQL 18, backend, frontend, Nginx и бота. Backend и бот используют общий Python-образ. При `BOT_ENABLED=false` бот остаётся в режиме ожидания.

## Production

### Подключение к серверу

```powershell
ssh -i "$env:USERPROFILE\.ssh\id_ed25519" Yurchik_Developer@5.63.159.107
```

### Настройка команды управления

Выполняется один раз:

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

Для разовой отладки БД с рабочего места подключайте необязательный оверрайд `infrastructure/compose.db-tunnel.yml`: он открывает PostgreSQL только на loopback хоста (`ssh -L 5432:127.0.0.1:5432 <хост>`). По умолчанию файл не входит в production-Compose и в алиас `lovrenta`: базовая конфигурация публикует только порт Nginx, и это проверяет job «Production deployment smoke». Временный туннель поднимайте отдельной командой с `-f /opt/lovrenta/infrastructure/compose.db-tunnel.yml` и после отладки пересоздавайте postgres без файла (`lovrenta up -d --wait postgres`), иначе port на loopback хоста останется открытым.

Production использует защищённый файл `/srv/lovrenta/production.env`. Создавать `.env` в корне репозитория не требуется.

### Авторизация GitHub

Если GitHub запрашивает парольную фразу SSH-ключа:

```bash
eval "$(ssh-agent -s)"
ssh-add ~/.ssh/lovrenta_github
```

Ключ остаётся разблокированным в течение работы SSH-агента.

### Обновление исходников

```bash
cd /opt/lovrenta
git pull --ff-only origin main
```

Обновление исходников не обновляет работающие контейнеры. После получения изменений необходимо выполнить сборку и пересоздание сервисов.

### Обычное обновление и пересборка

```bash
cd /opt/lovrenta

git pull --ff-only origin main && \
lovrenta config --quiet && \
lovrenta build backend frontend nginx && \
lovrenta run --rm backend alembic upgrade head && \
lovrenta run --rm backend alembic check && \
lovrenta up -d --no-build --pull never --no-deps --force-recreate --wait backend bot frontend nginx

lovrenta ps
```

Используется существующий кэш сборки. PostgreSQL не пересоздаётся.

Шаг `alembic upgrade head` обязателен: в production-режиме контейнер backend намеренно не выполняет миграции при старте (команда переопределена в `compose.production.yml`), а в режиме release worker их применяет deploy worker. Без этого шага новый код работает со старой структурой БД и отвечает 500 на запросы, читающие ещё не добавленные колонки. `alembic check` подтверждает, что после миграций схема согласована с моделями.

### Полная пересборка без кэша

```bash
cd /opt/lovrenta

lovrenta config --quiet && \
lovrenta build --no-cache backend frontend nginx && \
lovrenta up -d --no-build --pull never --no-deps --force-recreate --wait backend bot frontend nginx

lovrenta ps
```

Все слои прикладных образов собираются заново. Существующие данные сохраняются.

### Очистка кэша Docker

Проверка занимаемого пространства:

```bash
docker system df
docker system df -v
df -h
```

Очистка неиспользуемого кэша сборки:

```bash
sudo docker builder prune -f
```

Полная очистка неиспользуемого кэша сборки:

```bash
sudo docker builder prune -a -f
```

Очистка образов без тегов:

```bash
sudo docker image prune -f
```

Очистка действует на весь Docker-хост, а не только на Lovrenta. Работающие контейнеры и тома не удаляются, но последующие сборки могут занимать больше времени.

### Очистка кэша и полная пересборка

```bash
cd /opt/lovrenta

git pull --ff-only origin main && \
lovrenta config --quiet && \
sudo docker builder prune -a -f && \
lovrenta build --no-cache backend frontend nginx && \
lovrenta run --rm backend alembic upgrade head && \
lovrenta run --rm backend alembic check && \
lovrenta up -d --no-build --pull never --no-deps --force-recreate --wait backend bot frontend nginx

lovrenta ps
```

Используйте при проблемах со сборкой или необходимости полностью пересобрать приложение.

Ручная сборка предназначена для текущего режима эксплуатации с локальными образами. Для production под управлением release worker используйте проверенные образы по digest согласно [инструкции развёртывания](deployment.md). Не смешивайте два механизма обновления.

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

# Перезапуск всех прикладных сервисов
lovrenta restart backend bot frontend nginx

# Принудительное пересоздание без сборки
lovrenta up -d --no-build --pull never --no-deps --force-recreate --wait backend bot frontend nginx

# Запуск существующих контейнеров
lovrenta start

# Остановка проекта
lovrenta stop

# Использование ресурсов
docker stats --no-stream
docker system df
df -h
```

`restart` не пересобирает образы и не применяет изменения переменных окружения.

### Изменение переменных окружения

Резервное копирование и редактирование:

```bash
sudo cp -a /srv/lovrenta/production.env \
  /srv/lovrenta/production.env.bak.$(date +%Y%m%d-%H%M%S)

sudoedit /srv/lovrenta/production.env
```

Применение изменений:

```bash
lovrenta config --quiet && \
lovrenta up -d --no-build --pull never --no-deps --force-recreate --wait backend bot frontend nginx
```

Проверка:

```bash
lovrenta ps
lovrenta exec -T backend printenv AUTH_ORIGINS
lovrenta exec -T bot printenv TELEGRAM_WEBAPP_URL
```

Пересборка образов для изменения обычных переменных окружения не требуется. Изменение `POSTGRES_PASSWORD` не меняет пароль существующей роли PostgreSQL.

### Проверка Nginx

```bash
lovrenta exec -T nginx nginx -t -c /etc/nginx/production.conf && \
lovrenta exec -T nginx nginx -s reload -c /etc/nginx/production.conf
```

Проверка системного Nginx:

```bash
sudo nginx -t && sudo systemctl reload nginx
```

Production использует внешний TLS. Контейнер Nginx публикует HTTP только через `127.0.0.1:8077`.

### Проверка доступности

```bash
lovrenta ps

curl --fail http://127.0.0.1:8077/healthz
curl --fail http://127.0.0.1:8077/api/ready

curl --fail https://lovrenta.ru/healthz
curl --fail https://lovrenta.ru/api/ready
```

### Проверка миграций

```bash
lovrenta exec -T backend alembic current
lovrenta exec -T backend alembic heads
lovrenta exec -T backend alembic check
```

Перед обновлением, содержащим миграции, создайте резервную копию. Production-миграции выполняются согласно [инструкции развёртывания](deployment.md).

## Локальная разработка

Подготовьте `.env` по [шаблону](../.env.example).

### Сборка и запуск

```bash
docker compose config --quiet && \
docker compose up -d --build --wait

docker compose ps
```

### Пересборка без кэша

```bash
docker compose build --no-cache backend frontend nginx && \
docker compose up -d --wait
```

### Очистка кэша

```bash
docker builder prune -f
docker image prune -f
```

Полная очистка кэша сборки:

```bash
docker builder prune -a -f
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

- Не используйте `docker compose down -v`.
- Не используйте `docker volume prune`.
- Не используйте `docker system prune --volumes`.
- Не удаляйте тома `lovrenta_postgres_data` и `lovrenta_media_data`.
- Не удаляйте образы, необходимые для отката.
- Не добавляйте файлы окружения в Git.
- Не используйте `git clean -fdx` на production.
- Не ослабляйте права доступа к `production.env`.
- Перед миграциями и изменением секретов создавайте резервные копии.

## Связанные документы

- [Развёртывание](deployment.md)
- [База данных и миграции](database.md)
- [Резервное копирование](data-and-backups.md)
- [Production Compose](../compose.production.yml)
- [Шаблон production-окружения](../infrastructure/production.env.example)