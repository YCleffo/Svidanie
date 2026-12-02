# Разработка и тесты

Для работы в редакторе откройте корень репозитория. Для просмотра всего сайта с API и базой используйте [Docker](getting-started.md). Установка Python и Node.js на компьютер нужна, если вы хотите запускать проверки из терминала и пользоваться подсказками редактора.

## Python и виртуальное окружение на Windows

Установите Python 3.13. Виртуальное окружение `.venv` хранит зависимости проекта в отдельной папке. Выполните команды в PowerShell из корня репозитория. Запуск через путь к `python.exe` работает и без активации окружения. [Установщики Python для Windows](https://www.python.org/downloads/windows/)

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r apps/backend/requirements-dev.txt
.\.venv\Scripts\python.exe -m pip check
```

Если используете VS Code, в команде «Python: Select Interpreter» выберите `.venv\Scripts\python.exe`. Если редактор не видит пакет, проверьте, что он установлен в том же окружении.

```powershell
.\.venv\Scripts\python.exe -m ruff check apps/backend apps/bot scripts
.\.venv\Scripts\python.exe -m ruff format --check apps/backend apps/bot scripts
npx.cmd --yes pyright@1.1.414 --pythonpath .venv/Scripts/python.exe
.\.venv\Scripts\python.exe -m pytest
```

Для Pyright нужен Node.js. Для полного прогона тестов аудио и видео нужен `ffmpeg` в `PATH`. На странице загрузок выберите сборку для Windows, распакуйте её и добавьте папку с `ffmpeg.exe` в `PATH`, затем откройте новый терминал и проверьте команду `ffmpeg -version`. В серверном Docker-образе FFmpeg уже установлен. [Сборки FFmpeg](https://ffmpeg.org/download.html)

Проверки Python можно запустить и в Docker. Этот образ включает зависимости и FFmpeg. Команды запускаются из корня репозитория.

```powershell
docker build --target quality -f apps/backend/Dockerfile -t svidanie-python:quality .
docker run --rm --mount "type=bind,source=$($PWD.Path),target=/workspace,readonly" svidanie-python:quality python -m pytest -p no:cacheprovider
```

## Интерфейс

Установите Node.js ветки 24 и используйте npm версии 11 или 12, как указано в [`package.json`](../apps/frontend/package.json). Команда `npm.cmd` позволяет запускать npm в PowerShell без изменения политики запуска скриптов. [Загрузка Node.js](https://nodejs.org/en/download)

```powershell
node --version
npm.cmd --version
Set-Location apps/frontend
npm.cmd ci
npm.cmd run lint -- --max-warnings=0
npm.cmd run typecheck
npm.cmd test
npm.cmd run build
Set-Location ../..
```

## Браузерные тесты

Браузерные тесты Playwright создают аккаунты и меняют записи. Запускайте их на отдельном Docker-проекте с новой базой и отдельным портом. Ниже используется проект `svidanie-ci` и порт `8078`. Перед запуском убедитесь, что вы уже не используете это имя для другого стенда и что порт свободен.

Из нового окна PowerShell в корне проекта выполните следующие команды. Значения берутся из шаблона и переменных тестового процесса.

```powershell
$env:HTTP_PORT = '8078'
$env:POSTGRES_PASSWORD = 'ci-local-only'
$env:AUTH_ORIGINS = 'http://127.0.0.1:8078'
$env:BOT_ENABLED = 'false'
$env:TELEGRAM_AUTH_ENABLED = 'true'
$env:TELEGRAM_BOT_TOKEN = 'synthetic-test-token'
$env:TELEGRAM_BOT_USERNAME = 'synthetic_test_bot'
$env:PAYMENT_MODE = 'mock'
$env:PAYMENT_TEST_GUARD = 'isolated-ci-only'
$env:IDENTITY_TEST_PROJECT = 'svidanie-ci'
$env:E2E_BASE_URL = 'http://127.0.0.1:8078'
$env:E2E_ADMIN_LOGIN = 'ci-admin'
$env:E2E_ADMIN_PASSWORD = [guid]::NewGuid().ToString('N')

docker compose --env-file .env.example -p svidanie-ci up -d --build --wait
$env:E2E_ADMIN_PASSWORD | docker compose --env-file .env.example -p svidanie-ci exec -T backend python -m app.auth.bootstrap ci-admin --password-stdin

Set-Location apps/frontend
npm.cmd ci
npx.cmd playwright install chromium
npm.cmd run test:e2e
Set-Location ../..
```

Отдельный сценарий с Geoapify включается через `E2E_GEOAPIFY_MOCK=1` и требует настроенного публичного ключа на тестовом стенде. Запросы геокодера в этом сценарии имитирует Playwright.

После тестов остановите выделенный для них стенд. Следующая команда удалит его тестовую базу и файлы. Затем закройте окно PowerShell, чтобы тестовые переменные не применились к обычному запуску.

```powershell
docker compose --env-file .env.example -p svidanie-ci down --volumes
```

Те же проверки при отправке изменений запускает [GitHub Actions](../.github/workflows/ci.yml).

## Архив исходников

[Скрипт PowerShell](../scripts/create-project-zip.ps1) собирает текущие изменения Git. При чистом рабочем дереве он берёт весь проект. Для полного архива с картинками и медиа выполните команду ниже. ZIP с исходниками не заменяет [резервную копию базы и загруженных файлов](data-and-backups.md).

```powershell
.\scripts\create-project-zip.ps1 -Full -IncludeAssets -OutputPath Svidanie.zip
```

[К оглавлению](README.md)
