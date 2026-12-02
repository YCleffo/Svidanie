# Локальный запуск

Сайт запускается в Docker. Docker сам скачивает зависимости и поднимает приложение, базу данных и веб-сервер. Для обычного запуска виртуальное окружение Python не требуется.

## Установите программы

1. Установите Git и откройте новое окно PowerShell, чтобы команда `git` появилась в терминале. [Git для Windows](https://git-scm.com/install/win)
2. Установите Docker Desktop с WSL 2. Если установщик просит включить WSL, откройте PowerShell от имени администратора, выполните `wsl --install` и перезагрузите компьютер. Для уже установленного WSL можно выполнить `wsl --update`. [Docker Desktop для Windows](https://docs.docker.com/desktop/setup/install/windows-install/) · [Установка WSL](https://learn.microsoft.com/ru-ru/windows/wsl/install)
3. Откройте Docker Desktop и дождитесь запуска. Команды ниже выполняются в обычном PowerShell.

```powershell
git --version
docker compose version
docker info
```

На macOS используйте Docker Desktop, на Linux — Docker Engine с плагином Compose. В Bash вместо `Copy-Item .env.example .env` выполните `cp .env.example .env`. [Docker Desktop для macOS](https://docs.docker.com/desktop/setup/install/mac-install/) · [Docker Engine для Ubuntu](https://docs.docker.com/engine/install/ubuntu/)

## Настройте проект и запустите сайт

Если проект уже скачан, откройте в терминале папку, где находится [`compose.yml`](../compose.yml). Иначе скачайте проект и войдите в его папку.

```powershell
git clone https://github.com/YCleffo/Svidanie.git
Set-Location Svidanie
```

Создайте файл настроек при первом запуске. Если файл уже существует, сразу откройте его в редакторе.

```powershell
if (-not (Test-Path -LiteralPath .env)) { Copy-Item .env.example .env }
notepad .env
```

Замените значение `POSTGRES_PASSWORD` длинным случайным паролем. Держите `.env` у себя на компьютере. В нём могут быть пароли и ключи интеграций. После создания базы изменение пароля в одном только `.env` не изменит пароль в PostgreSQL.

```powershell
docker compose config --quiet
docker compose up -d --build --wait
docker compose ps
```

После запуска откройте главную страницу и попробуйте выбрать шаблон и пройти предпросмотр в конструкторе. [Главная страница](http://127.0.0.1:8077/) · [Конструктор](http://127.0.0.1:8077/constructor)

Создание администратора описано в руководстве по панели управления. Для авторизации автора и оплаты потребуется настройка внешних сервисов. [Администрирование](administration.md) · [Интеграции](integrations.md)

## Остановите или обновите сайт

- `docker compose stop` останавливает контейнеры. Данные остаются на диске.
- `docker compose up -d --wait` снова запускает сайт.
- `docker compose up -d --build --wait` пересобирает приложение после изменения кода. Перед обновлением стенда с ценными данными [сделайте резервную копию](data-and-backups.md).
- `docker compose down` удаляет контейнеры и сеть проекта. Именованные тома базы и медиа сохраняются. Параметр `--volumes` удаляет их вместе с данными.

## Если сайт не открывается

| Что видно | Что проверить |
| --- | --- |
| Docker не находит сервер | Убедитесь, что Docker Desktop запущен и работает в режиме Linux-контейнеров. |
| Compose не находит `compose.yml` | Проверьте текущую папку командой `Get-Location`. |
| Порт 8077 занят | Укажите другой `HTTP_PORT` в `.env` и замените порт в обоих адресах `AUTH_ORIGINS`. Снова выполните `docker compose up -d --wait` и откройте новый адрес. |
| Сборка прервалась во время скачивания | Проверьте сеть и доступ к реестрам образов и пакетов, затем повторите сборку. |
| Сайт открывается, но сервер не готов | Посмотрите состояние и журналы командой ниже. |

```powershell
docker compose ps
docker compose logs --tail 80 postgres backend frontend nginx
```

Адрес [проверки готовности API](http://127.0.0.1:8077/api/ready) должен вернуть `status: ok` и `database: connected`. Если вы меняли порт, подставьте его в адрес.

[К оглавлению](README.md)
