# Разработка

Требуются Python 3.13, Node.js 24, npm 11 или 12 и Docker с Compose. Для локальных тестов аудио и видео нужен FFmpeg в `PATH`. Образ Python включает FFmpeg.

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r apps/backend/requirements-dev.txt
npm.cmd --prefix apps/frontend ci
```

В редакторе используйте Python из `.venv`. Для сквозного запуска поднимите [Compose](DOCKER.md). Для тестов, создающих записи, используйте [изолированный стенд](testing.md).

Для локальной разработки интерфейса доступна команда `npm.cmd --prefix apps/frontend run dev`. Полный сценарий с API, проксированием и cookies воспроизводится в Compose.

Python-зависимости фиксируются в [requirements.lock.txt](../apps/backend/requirements.lock.txt), зависимости JavaScript — в [package-lock.json](../apps/frontend/package-lock.json). При обновлении зависимостей запускайте аудит и сборки.

Для архива исходников можно использовать [скрипт PowerShell](../scripts/create-project-zip.ps1). Пользовательские данные сохраняет [операционная резервная копия](data-and-backups.md).
