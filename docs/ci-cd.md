# CI и выпуск

[Foundation CI](../.github/workflows/ci.yml) запускается при push, запросе на слияние или вручную через `workflow_dispatch`. Для одной ветки более новый запуск отменяет предыдущий.

| Job | Проверки |
| --- | --- |
| Python quality | Установка зависимостей, Ruff, форматирование, Pyright, FFmpeg, pytest и аудит |
| Frontend quality | npm ci, аудит, ESLint, TypeScript, Vitest и production build |
| Docker integration | Сборка и готовность Compose, миграции, Chromium Playwright, smoke-тесты, SEO в Chromium, Firefox и WebKit и восстановление |
| Production deployment smoke | Реальный запуск production Compose с временными TLS-сертификатом и Docker secrets, миграции, HTTPS, готовность API и проверка выключенной оплаты |

Интеграции запускаются после успешных проверок Python и frontend. В Playwright отдельный прогон тестирует Geoapify с синтетическим ключом, а [проверка покрытия](../scripts/ci/check-e2e.py) сопоставляет два временных JSON-результата. Временные стеки удаляются после выполнения.

Развёртывание выполняется отдельно по [серверной инструкции](deployment.md). Выпуск сверяйте с успешным запуском для конкретного SHA. При сбое откройте первый упавший шаг и воспроизведите его из [руководства](testing.md).
