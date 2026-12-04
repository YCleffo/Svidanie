# Конфигурация

[Локальный шаблон](../.env.example) используется базовым Compose. [Серверный шаблон](../infrastructure/production.env.example) передаётся через `--env-file` вместе с `compose.production.yml`. Изменения окружения вступают в силу после пересоздания соответствующего контейнера.

| Область | Переменные |
| --- | --- |
| Проект и HTTP | `COMPOSE_PROJECT_NAME`, `HTTP_PORT`, `SVIDANIE_PYTHON_IMAGE` |
| База данных | `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD`; `POSTGRES_HOST` внутри Compose равен `postgres` |
| Сайт и SEO | `SITE_ORIGIN`, `SITE_INDEX_PUBLIC`; сервер берёт origin из `PUBLIC_ORIGIN` |
| Сессии | `AUTH_ORIGINS`, `AUTH_COOKIE_SECURE`; сервер использует канонический HTTPS origin и Secure cookies |
| TLS | `TLS_BIND_ADDRESS`, `TLS_PORT`, `TLS_CERT_DIR`, `SECRET_DIR` |
| Telegram | `TELEGRAM_AUTH_ENABLED`, `TELEGRAM_BOT_TOKEN`, `TELEGRAM_BOT_USERNAME`, `TELEGRAM_WEBAPP_URL`, `BOT_ENABLED`, `TELEGRAM_STARS_ENABLED`, `TELEGRAM_STARS_REFUNDS_ENABLED` |
| Платежи | `PAYMENT_MODE`, `PAYMENT_TEST_GUARD`, `PAYMENT_RETURN_ORIGIN`, `YOOKASSA_SHOP_ID`, `YOOKASSA_SECRET_KEY`, `PAYMENT_TEST_REFUNDS_ENABLED`, `PAYMENT_LIVE_APPROVED`, `PAYMENT_FISCAL_EXTERNAL_CONFIRMED` |
| Метрика | `METRICA_CLIENT_ID`, `METRICA_CLIENT_SECRET`, `METRICA_ENCRYPTION_KEY` |
| Карты | `GEOAPIFY_PUBLIC_KEY`, `PHOTON_REVERSE_URL` |

В production пароль PostgreSQL, токен Telegram и ключ ЮKassa читаются из файлов секретов. Служебное значение `POSTGRES_PASSWORD` в серверном шаблоне нужно для обработки базового YAML до применения серверного файла. Переменные Метрики и карт можно добавить к серверному env-файлу по локальному шаблону.

При пустом ключе Geoapify отображается карта OpenStreetMap. Для локальной разработки можно явно указать PHOTON_REVERSE_URL=https://photon.komoot.io/reverse; публичный сервис не гарантирует доступность. Для обратного поиска в production укажите URL своего Photon или `disabled`. Ручная точка и текст доступны при сбое поиска.

[Telegram](telegram.md) · [Платежи](payments.md) · [Яндекс Метрика](administration.md#яндекс-метрика)
