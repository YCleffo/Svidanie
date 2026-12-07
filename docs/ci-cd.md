# CI и выпуск

[Foundation CI](../.github/workflows/ci.yml) запускается при push, запросе на слияние или вручную через `workflow_dispatch`. Для одной ветки более новый запуск отменяет предыдущий.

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
| Production deployment smoke | Реальный запуск production Compose с временными TLS-сертификатом и Docker secrets, миграции, HTTPS, готовность API и проверка выключенной оплаты |

SEO выполняется в официальном образе Playwright Noble с готовыми Chromium, Firefox и WebKit. Версия образа должна совпадать с lockfile frontend; digest amd64 закреплён в workflow. При обновлении Playwright обновляйте оба. Node 24 берётся из setup-node и монтируется в контейнер read-only. Браузерный контейнер доступается к изолированному Compose через host network Linux runner без Docker socket и production-секретов. Остальные E2E-группы по-прежнему устанавливают Chromium.

Docker build запускается одновременно с Python, frontend и production. После сборки интеграционные runner загружают один и тот же архив образов этого запуска и поднимают собственный одноразовый проект `svidanie-ci` с отдельными БД, сетью и томами. Проверки внутри одной группы последовательны; падение группы не отменяет остальные (`fail-fast: false`). Локальный прогон остаётся однопоточным. [Проверка покрытия](../scripts/ci/check-e2e.py) отвергает недостающие, повторяющиеся, упавшие и нестабильные тесты и разрешает только взаимно исключающие пропуски двух конфигураций геокодера. Итоговый Docker integration требует успеха всех jobs. Временные стеки удаляются всегда после подтверждения изоляции; CI-артефакты живут один день. Если срок хранения истёк, повторите весь workflow, а не только упавшую задачу. Скорость зависит от очереди runner и передачи образов.

Развёртывание выполняется отдельно по [серверной инструкции](deployment.md). Выпуск сверяйте с успешным запуском для конкретного SHA. При сбое откройте первый упавший шаг и воспроизведите его из [руководства](testing.md).
