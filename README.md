# Loventra

Loventra — русскоязычный сайт для создания электронных открыток и личных приглашений. Автор выбирает шаблон, добавляет текст и медиа, настраивает открытие и отправляет опубликованную ссылку. Получатель открывает её без аккаунта. Репозиторий называется `Svidanie`.

## Запустить у себя

На Windows установите Git и Docker Desktop, затем запустите Docker Desktop и дождитесь, пока он будет готов. Для запуска проекта Python и Node.js на компьютере не нужны. Docker сам устанавливает зависимости и запускает базу данных. [Git для Windows](https://git-scm.com/install/win) · [Docker Desktop для Windows](https://docs.docker.com/desktop/setup/install/windows-install/)

В PowerShell перейдите в папку, где хотите разместить проект, и скачайте его. Если проект уже скачан, откройте его папку и переходите к проверке Docker.

```powershell
git clone https://github.com/YCleffo/Svidanie.git
Set-Location Svidanie
```

```powershell
docker compose version
if (-not (Test-Path -LiteralPath .env)) { Copy-Item .env.example .env }
notepad .env
```

Перед первым запуском замените значение `POSTGRES_PASSWORD` из шаблона своим длинным случайным паролем и сохраните файл.

```powershell
docker compose up -d --build --wait
```

Откройте [сайт](http://127.0.0.1:8077/) или [конструктор](http://127.0.0.1:8077/constructor). При первом запуске Docker скачивает образы и собирает приложение, поэтому это может занять несколько минут. Локальный сайт доступен только на вашем компьютере. Вход через Telegram и оплата по умолчанию выключены.

Для первого входа в [панель управления](http://127.0.0.1:8077/admin) создайте администратора и дважды введите пароль длиной от 12 символов.

```powershell
docker compose exec backend python -m app.auth.bootstrap admin
```

Чтобы остановить сайт и потом запустить его с теми же данными, выполните `docker compose stop` и `docker compose up -d --wait` соответственно.

## Руководства

- [Установка Docker, настройка `.env` и решение проблем с запуском](docs/getting-started.md)
- [Как создать открытку, поделиться ссылкой и ответить на приглашение](docs/user-guide.md)
- [Вход в панель управления, шаблоны, поддержка и платежи](docs/administration.md)
- [Настройка Telegram, ЮKassa, Stars, Метрики и карт](docs/integrations.md)
- [Тестовый бот через ngrok, от создания открытки до ответа получателя](docs/telegram-test.md)
- [Виртуальное окружение Python, зависимости и тесты](docs/development.md)
- [Устройство проекта и расположение кода](docs/architecture.md)
- [Публикация на сервере, HTTPS и обновления](docs/deployment.md)
- [Хранение данных, резервное копирование и восстановление](docs/data-and-backups.md)
