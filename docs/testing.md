# Тестирование

Запускайте проверки Python из корня репозитория в окружении Python 3.13 с FFmpeg в `PATH`.

```bash
python -m pip check
ruff check apps/backend apps/bot scripts
ruff format --check apps/backend apps/bot scripts
npx --yes pyright@1.1.414
python -m pytest
pip-audit -r apps/backend/requirements.lock.txt --no-deps --disable-pip
```

Из каталога `apps/frontend`:

```bash
npm ci
npm audit --audit-level=moderate
npm run lint -- --max-warnings=0
npm run typecheck
npm test
npm run build
npx playwright install chromium firefox webkit
```

## Интеграции и E2E

Production smoke в [Foundation CI](../.github/workflows/ci.yml) загружает те же образы, что остальные интеграции. Сценарий `bash scripts/ci/production-smoke.sh` поднимает только одноразовый проект `svidanie-ci`, использует host-network Nginx с временным сертификатом и проверяет два прокси, Secure cookies, Origin, лимиты по IP, логирование, мастер и повторный запуск с теми же данными. В отдельной базе проверяется переход с предыдущей миграции с сохранением контактов, юридической истории и подтверждённой production-установки. Мастер проверяется в закрытом, предварительном публичном и подтверждённом режиме с синтетическими ключами и без обращения к платёжному провайдеру. Для локального запуска сначала соберите образы `svidanie-ci`, либо явно передайте `SMOKE_PYTHON_IMAGE`, `SMOKE_FRONTEND_IMAGE` и `SMOKE_NGINX_IMAGE`. Сценарии отказов worker проверяются командой `python -m pytest scripts/ops/test_deploy.py`.

[Локальный прогон](../scripts/ops/local_acceptance.py) создаёт одноразовый проект `svidanie-ci` на `127.0.0.1:18077`. На Windows этот скрипт использует установленный Chrome. Он генерирует учётные данные тестового администратора, применяет миграции и запускает браузерные тесты с синтетическим Telegram и mock-оплатой.

```bash
python scripts/ops/local_acceptance.py --preflight
python scripts/ops/local_acceptance.py
```

Для проверки только Метрики: `python scripts/ops/local_acceptance.py --smoke-only metrica`. Полный прогон включает smoke-тесты [scripts/ci](../scripts/ci), режим публичного SEO, нагрузочный пробник и проверочное восстановление базы. Флаг `--browser-only` оставляет сокращённый прогон E2E с проверкой обеих конфигураций геокодера. Тест карты с ключом работает в отдельной конфигурации, а проверка итогов требует покрытия обеих ветвей.

Для повторения отдельного браузерного сценария на уже подготовленном стенде задайте `E2E_BASE_URL` и запустите `npm run test:e2e -- <имя-файла>`. Сценарии с изменением данных также требуют тестового проекта и учётных данных из [workflow](../.github/workflows/ci.yml). Локальные тесты провайдеров используют синтетические данные и заглушки транспорта. Ручная проверка Telegram выполняется при [обычном локальном запуске](telegram.md#локальный-запуск-с-обычным-ботом).

Проверяйте основные экраны от 320 до 1920 px, фокус клавиатуры, видимую область диалога, восстановление черновика и режим уменьшенного движения. Для Chromium, Firefox и WebKit используйте `--browser` при выборе сценариев с поддержкой соответствующего браузера.

Для отдельной приёмки монетизации выполните `python scripts/ops/local_acceptance.py --payments-only` (Windows: ` .\\.venv\\Scripts\\python.exe scripts/ops/local_acceptance.py --payments-only`). Команда запускает только изолированный проект `svidanie-ci`, проверяет схему Alembic, возвраты с таймаутами, платные правки и продления, промокоды, сертификаты, Premium, потерянный ответ провайдера, конкурентные операции приватности, Stars и хранилище ключей. Используются синтетические данные и подменённые вызовы провайдера, без реальных платежей. Рабочие контейнеры и БД не удаляются.

В GitHub CI браузерные сценарии разделены на четыре `--shard=N/4`, каждый с `--workers=1` и собственной БД. Строгий итоговый контроль сверяет полный `--list --reporter=json` со всеми результатами и альтернативным прогоном геокодера. Локальный `local_acceptance.py` сохраняет прежний последовательный режим. Проверка истечения срока создаёт собственную оплачиваемую mock-открытку, не зависит от того, какие браузерные сценарии выполнялись до неё.
