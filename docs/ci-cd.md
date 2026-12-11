# CI и выпуск

[Foundation CI](../.github/workflows/ci.yml) запускается при push, запросе на слияние или вручную через `workflow_dispatch`. Для веток кроме `main` более новый запуск отменяет предыдущий. На `main` текущий выпуск не прерывается новым push, а перед публикацией и отправкой на VPS проверяется актуальный HEAD.

| Job | Проверки |
| --- | --- |
| Python quality | Установка зависимостей, Ruff, форматирование, Pyright, FFmpeg, pytest и аудит |
| Frontend quality | npm ci, аудит, ESLint, TypeScript, Vitest и production build |
| Docker build | Одна сборка backend, frontend и Nginx для всех интеграций; временный архив образов |
| Integration / E2E 1–4 | Playwright sharding по файлам, отдельная БД и один worker на runner |
| Integration / Geocoder, SEO | Настроенный геокодер; SEO в Chromium, Firefox и WebKit |
| Integration / API and lifecycle, Privacy and quotas, Payments | Независимые функциональные группы, миграции и готовность Compose |
| Integration / Legal, Metrica, support; Stars and merchant vault | Отдельные базы для прежних изолированных проверок |
| Integration / Backup and restore | Резервное копирование, восстановление и проверка готовности |
| E2E coverage gate | Сверка всех четырёх JSON-шардов с полным списком Playwright и альтернативным геокодером |
| Docker integration | Итоговый обязательный статус всех задач |
| Production deployment smoke | Те же образы в production Compose за отдельным Nginx с временным TLS, секреты, миграции, HTTPS, готовность, мастер, защита прокси и сохранение данных при пересоздании |

Все браузерные CI-группы (E2E, Geocoder, SEO) используют официальный образ Playwright Noble с готовыми Chromium, Firefox и WebKit без установки apt-пакетов. E2E и Geocoder работают в Chromium, SEO — во всех трёх. Версия образа сверяется с lockfile frontend; digest amd64 закреплён в workflow. При обновлении Playwright обновляйте оба. Node 24 из setup-node монтируется read-only. Общий [запускатель](../scripts/ci/playwright.sh) подключает контейнер к изолированному Compose через host network Linux runner, передаёт только тестовые переменные и сохраняет JSON-отчёты в прежнюю папку runner. Docker socket и production-секреты не передаются.

Docker build запускается одновременно с Python, frontend и production. После сборки интеграционные runner загружают один и тот же архив образов этого запуска и поднимают собственный одноразовый проект `svidanie-ci` с отдельными БД, сетью и томами. Проверки внутри одной группы последовательны; падение группы не отменяет остальные (`fail-fast: false`). Локальный прогон остаётся однопоточным. [Проверка покрытия](../scripts/ci/check-e2e.py) отвергает недостающие, повторяющиеся, упавшие и нестабильные тесты и разрешает только взаимно исключающие пропуски двух конфигураций геокодера. Итоговый Docker integration требует успеха всех jobs. Временные стеки удаляются всегда после подтверждения изоляции; CI-артефакты живут один день. Если срок хранения истёк, повторите весь workflow, а не только упавшую задачу. Скорость зависит от очереди runner и передачи образов.

После успешного итогового Docker integration job **Publish checked release images** публикует тот же архив образов без пересборки. В теге есть SHA и идентификатор попытки, сервер получает неизменяемые digest. Pull request не может публиковать или деплоить. Job **Deploy production** использует GitHub Environment `production` и запускается только при включённом repository gate. На VPS отдельный gate, блокировка, монотонный номер выпуска и проверка опубликованных образов. Bootstrap и включение описаны в [серверной инструкции](deployment.md). При сбое откройте первый упавший шаг и воспроизведите его из [руководства](testing.md).
