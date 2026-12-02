# Docker — Loventra

Команды выполняются из корня репозитория в PowerShell. Нужны запущенный Docker Desktop и настроенный `.env` (см. [Локальный запуск](getting-started.md)). Не публикуйте содержимое `.env`.

```powershell
cd "$HOME\Documents\Programming\Svidanie"
docker compose config --services
docker compose ps
```

## 1. Быстрая пересборка после правок

**После изменения Vue, CSS, TypeScript или другого frontend-кода:**

```powershell
docker compose build frontend
if ($LASTEXITCODE -ne 0) { throw 'Frontend build failed' }
docker compose up -d --no-deps --wait frontend
if ($LASTEXITCODE -ne 0) { throw 'Frontend startup failed' }
docker compose exec -T nginx nginx -t
if ($LASTEXITCODE -ne 0) { throw 'Nginx configuration check failed' }
docker compose exec -T nginx nginx -s reload
docker compose ps frontend nginx
curl.exe -fsS -o NUL -w 'HTTP %{http_code}' http://127.0.0.1:8077/constructor
```

После успешного выполнения обновите страницу (`Ctrl+F5`). Если `HTTP_PORT` изменён в `.env`, используйте его вместо `8077`. Перезагрузка nginx нужна, чтобы актуализировать адрес пересозданного upstream-контейнера. Обычный `docker compose restart frontend` не включает изменения исходников в образ.

**После изменения Python backend или бота:**

```powershell
docker compose build backend
if ($LASTEXITCODE -ne 0) { throw 'Backend build failed' }
docker compose up -d --no-deps --wait backend bot
if ($LASTEXITCODE -ne 0) { throw 'Backend or bot startup failed' }
docker compose exec -T nginx nginx -t
if ($LASTEXITCODE -ne 0) { throw 'Nginx configuration check failed' }
docker compose exec -T nginx nginx -s reload
docker compose ps
curl.exe -fsS http://127.0.0.1:8077/api/ready
```

Backend и bot используют общий образ `svidanie-python:local`. Перед изменениями схемы базы сделайте резервную копию. При старте backend выполняется `alembic upgrade head`.

**Пересборка всего стека:**

```powershell
docker compose build
if ($LASTEXITCODE -ne 0) { throw 'Build failed' }
docker compose up -d --wait
if ($LASTEXITCODE -ne 0) { throw 'Startup failed' }
docker compose exec -T nginx nginx -s reload
docker compose ps
```

## 2. Запуск и остановка

```powershell
docker compose up -d --wait       # Запустить существующие образы
docker compose stop              # Остановить контейнеры, не удаляя данные
docker compose start             # Запустить остановленные контейнеры
docker compose restart frontend  # Перезапустить существующий контейнер
docker compose down              # Удалить контейнеры и сеть, сохранить именованные тома
```

Сервисы: `postgres`, `backend`, `bot`, `frontend`, `nginx`. PostgreSQL 18 хранит данные в `postgres_data`, загруженные файлы — в `media_data`. Используйте одно и то же имя Compose-проекта и те же параметры Compose при запуске и резервном копировании.

## 3. Диагностика

```powershell
docker compose ps -a
docker compose logs --tail=100 frontend
docker compose logs --tail=100 backend
docker compose logs --tail=100 bot
docker compose logs --tail=100 postgres
docker compose logs --tail=100 nginx
docker compose logs -f --tail=50 frontend backend
docker stats --no-stream
docker system df
docker compose exec -T nginx nginx -t
docker compose exec -T frontend node -e "fetch('http://127.0.0.1:3000/healthz').then(r=>{console.log(r.status);if(!r.ok)process.exit(1)})"
curl.exe -fsS http://127.0.0.1:8077/healthz
curl.exe -fsS http://127.0.0.1:8077/api/ready
```

Если nginx отвечает 502 после пересоздания frontend/backend, проверьте `docker compose ps`, дождитесь healthy, проверьте конфигурацию nginx и выполните reload. Если изменились файлы nginx, `docker compose exec -T nginx nginx -t` должен завершиться успешно перед reload. Для выхода из просмотра логов используйте `Ctrl+C`.

## 4. Миграции и база

```powershell
docker compose exec -T backend alembic current
docker compose exec -T backend alembic heads
docker compose exec -T backend alembic history
docker compose exec postgres sh -c 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB"'
```

Выход из psql: `\q`. Обычно вручную запускать миграции не требуется: backend применяет их при старте. При необходимости после резервной копии и остановки записывающих служб можно выполнить `docker compose run --rm --no-deps backend alembic upgrade head` при запущенном PostgreSQL. Не откатывайте миграции без проверенного плана восстановления.

## 5. Резервное копирование

См. [Данные и резервные копии](data-and-backups.md). Для локального проекта `svidanie` используются штатные скрипты (Python 3.13):

```powershell
docker compose -p svidanie stop backend bot
py -3.13 scripts/ops/backup.py create --project svidanie --destination C:\LoventraBackups
docker compose -p svidanie up -d --wait backend bot
docker compose -p svidanie exec -T nginx nginx -s reload
```

Если создание копии завершилось ошибкой, всё равно восстановите работу служб командами запуска и reload. Проверяйте копию командой `py -3.13 scripts/ops/backup.py verify 'C:\LoventraBackups\папка-копии'`. Не храните архивы с личными данными и секретами в Git.

## 6. Очистка без потери данных

```powershell
docker system df
docker image prune
docker builder prune
```

Эти команды требуют подтверждения, могут затронуть неиспользуемые образы и кэш других проектов на этом Docker-хосте. Не нужны для обычной пересборки. Если подозреваете проблему с кэшем, можно использовать `docker compose build --no-cache frontend`, затем обычные команды запуска и reload из раздела 1.

**Не используйте для обычного обновления:** `docker compose down -v`, `docker volume prune`, `docker volume rm`, `docker system prune --volumes`. Удаление томов может уничтожить PostgreSQL и пользовательские файлы. Сначала сделайте и проверьте резервную копию.

[К оглавлению](README.md) · [Разработка](development.md) · [Развёртывание](deployment.md)
