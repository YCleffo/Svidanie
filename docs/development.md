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

Браузерные тесты Playwright создают аккаунты и меняют записи. Не запускайте изменяющие данные интеграции на основном сайте. Используйте автоматический изолированный стенд `svidanie-ci` на `127.0.0.1:18077`. На Windows требуется установленный Google Chrome, Docker Desktop и зависимости из предыдущих разделов.

Из корня репозитория:

```powershell
.\.venv\Scripts\python.exe scripts/ops/local_acceptance.py --r3-only --preflight
.\.venv\Scripts\python.exe scripts/ops/local_acceptance.py --r3-only
```

Первая команда только проверяет изоляцию. Вторая создаёт новую тестовую базу, отдельный том медиа, сеть и образы; не наследует рабочие секреты, использует случайный пароль и синтетический Telegram-токен, mock-оплату. Реальный бот и Stars отключены. Скрипт проверяет миграции, идентификацию, медиа, полный Playwright и истечение срока приглашений; затем повторяет тесты карты с синтетическим Geoapify-ключом и перехватом запросов. JSON-отчёты сохраняются в папке, указанной в `REPORT_DIR`. Допустим ровно один пропуск в каждом из двух прогонов: взаимоисключающие конфигурации геокодера.

Для быстрого повторения только ранее пропущенных интеграций добавьте `--remaining`; это не заменяет полный прогон. Скрипт откажется стартовать при занятых порте, контейнерах, сети или томах тестового проекта. При завершении автоматически удаляет только созданные им тестовые ресурсы. Если выполнение было принудительно прервано, сначала проверьте принадлежность оставшихся ресурсов; не удаляйте неизвестные контейнеры и тома.

Не запускайте параллельно два экземпляра приёмки. Не используйте реальный токен или платёжные ключи.

Те же проверки при отправке изменений запускает [GitHub Actions](../.github/workflows/ci.yml).

## Архив исходников

[Скрипт PowerShell](../scripts/create-project-zip.ps1) собирает текущие изменения Git. При чистом рабочем дереве он берёт весь проект. Для полного архива с картинками и медиа выполните команду ниже. ZIP с исходниками не заменяет [резервную копию базы и загруженных файлов](data-and-backups.md).

```powershell
.\scripts\create-project-zip.ps1 -Full -IncludeAssets -OutputPath Svidanie.zip
```

[К оглавлению](README.md)
