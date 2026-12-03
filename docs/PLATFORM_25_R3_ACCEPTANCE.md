# PLATFORM_25_R3 — изолированный стенд и пропущенные E2E

Дата: 03.12.2026. Статус: локальная приёмка пройдена, R3 закрыт.

## Изоляция

- Проект `svidanie-ci`, HTTP только на `127.0.0.1:18077`, отдельные сеть и тома PostgreSQL/медиа.
- Образы `svidanie-ci-python:local` и `svidanie-ci-frontend`. Рабочий тег backend сохранён.
- Случайные пароли, синтетический Telegram-токен, mock-оплата. Реальный бот и Stars отключены; для Photon отключён сетевой reverse lookup.
- Основной проект `svidanie` на 8077 не пересоздавался. После очистки тестовых ресурсов он остался healthy; /api/ready — HTTP 200.

## Изменения

- scripts/ops/local_acceptance.py: Windows Docker CLI discovery при очищенном окружении, явный compose-файл и env-шаблон, отдельный режим --r3-only, --preflight, проверки порта/сети/томов/образа и синтетической конфигурации.
- compose.yml: параметризован тег Python-образа, по умолчанию прежний svidanie-python:local.
- docs/development.md: безопасная воспроизводимая инструкция запуска вместо ручного набора переменных.

## Результаты

| Проверка | Итог |
| --- | --- |
| Изоляция, Docker build, readiness | PASS |
| Alembic check | PASS |
| Создание тестового администратора | PASS |
| Identity, concurrent poll, media smoke | PASS |
| Полный Playwright E2E | 194 passed, 1 skipped, 0 failed, 0 flaky |
| Geoapify с синтетическим ключом | 8 passed, 1 skipped, 0 failed, 0 flaky |
| Invitation expiry smoke | PASS, 6 маршрутов возвращают HTTP 410 |
| Ruff check, Ruff format, git diff --check | PASS |
| Очистка тестового проекта | PASS |
| Рабочий стек после приёмки | HTTP 200 |

Оба пропуска проверены по JSON: baseline пропускает configured geocoder; второй прогон пропускает fallback automatic reverse. Каждый из 195 уникальных E2E прошёл в соответствующей конфигурации. Все 17 ранее пропущенных сценариев покрыты. Код завершения скрипта 0; R3_ACCEPTANCE_PASS.

Доказательства: локальная папка REPORT_DIR (e2e.json, geocoder.json), C:\Users\Yuran\AppData\Local\Temp\loventra-r3-ot817n5k. Не публиковать сырые артефакты с тестовыми сессиями.

## Повтор

```powershell
.\.venv\Scripts\python.exe scripts/ops/local_acceptance.py --r3-only --preflight
.\.venv\Scripts\python.exe scripts/ops/local_acceptance.py --r3-only
```

## Границы

Геокодер и Telegram SDK проверены с синтетическими данными/подменой транспорта; реальный Telegram, платежи, возвраты и внешние провайдеры не проверялись. CI GitHub не запускался; нагрузка, production-инфраструктура и восстановление бэкапов остаются последующим этапам. Предупреждение Docker о jobs extension при down не повлияло на код завершения; отсутствие тестовых сети и томов проверено отдельно. Коммитов и push не выполнялось.
