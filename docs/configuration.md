# Конфигурация

[Локальный шаблон](../.env.example) используется базовым Compose. [Серверный шаблон](../infrastructure/production.env.example) передаётся через `--env-file` вместе с `compose.production.yml`. Изменения окружения вступают в силу после пересоздания соответствующего контейнера.

| Область | Переменные |
| --- | --- |
| Локальный проект и HTTP | `COMPOSE_PROJECT_NAME`, `HTTP_PORT`. Production закреплён за `lovrenta` и `127.0.0.1:8077` |
| Образы релиза | `SVIDANIE_PYTHON_IMAGE`, `SVIDANIE_FRONTEND_IMAGE`, `SVIDANIE_NGINX_IMAGE`. Production runner передаёт digest, не храните теги релиза в ENV |
| База данных | `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD`; `POSTGRES_HOST` внутри Compose равен `postgres` |
| Сайт и SEO | `SITE_ORIGIN`, `SITE_INDEX_PUBLIC`; сервер берёт origin из `PUBLIC_ORIGIN` |
| Сессии | `AUTH_ORIGINS`, `AUTH_COOKIE_SECURE`; сервер использует канонический HTTPS origin и Secure cookies |
| Секреты | `SECRET_DIR` (обычно `/srv/lovrenta/secrets`). TLS-ключи читаются только системным Nginx из хранилища Certbot |
| Telegram | `TELEGRAM_AUTH_ENABLED`, `TELEGRAM_BOT_TOKEN`, `TELEGRAM_BOT_USERNAME`, `TELEGRAM_WEBAPP_URL`, `TELEGRAM_PROXY_URL`, `BOT_ENABLED`, `TELEGRAM_STARS_ENABLED`, `TELEGRAM_STARS_REFUNDS_ENABLED` |
| Платежи | `PAYMENT_CREDENTIALS_KEY`, `PAYMENT_MODE`, `PAYMENT_RETURN_ORIGIN`, `YOOKASSA_SHOP_ID`, `YOOKASSA_SECRET_KEY`, `PAYMENT_LIVE_APPROVED`, `PAYMENT_FISCAL_EXTERNAL_CONFIRMED`, `GIFT_CERTIFICATES_LIVE_ENABLED`, `PAYMENT_RECEIPT_VAT_CODE` |
| Метрика | OAuth через `/admin/setup`; `METRICA_CLIENT_ID` и необязательный `METRICA_CLIENT_SECRET` — резервная настройка при отсутствии OAuth-данных в БД; `METRICA_ENCRYPTION_KEY` — отдельный ключ шифрования, иначе используется `PAYMENT_CREDENTIALS_KEY` |
| Карты | `GEOAPIFY_PUBLIC_KEY`, `PHOTON_REVERSE_URL` |

В production пароль PostgreSQL и ключ шифрования `payment_credentials_key` читаются из файлов секретов. Токен Telegram хранится зашифрованным в `installation_state` и применяется без изменения ENV. Ключ ЮKassa хранится в существующем хранилище. Пустые файлы `telegram_bot_token` и `yookassa_secret_key` поддерживают совместимость Compose. `PAYMENT_MODE=yookassa_live` разрешает боевой режим только после завершения мастера. `PAYMENT_MODE=disabled` отключает оплату, но не мастер. Старые переменные подтверждения не обходят инициализацию. Служебное значение `POSTGRES_PASSWORD` в серверном шаблоне нужно для обработки базового YAML до применения серверного файла. Переменные Метрики и карт можно добавить к серверному env-файлу по локальному шаблону.

При пустом ключе Geoapify отображается карта OpenStreetMap. Для локальной разработки можно явно указать PHOTON_REVERSE_URL=https://photon.komoot.io/reverse; публичный сервис не гарантирует доступность. Для обратного поиска в production укажите URL своего Photon или `disabled`. Ручная точка и текст доступны при сбое поиска.

`TELEGRAM_PROXY_URL` — необязательный URL HTTP-прокси Bot API. Настройка распространяется на backend, включая проверку токена, и на bot. Пустое значение означает прямое подключение. Рабочий URL задавайте в защищённом серверном env-файле, не в репозитории. Реквизиты исполнителя и подтверждения запуска хранятся в БД и редактируются через мастер.

[Telegram](telegram.md) · [Платежи](payments.md) · [Яндекс Метрика](administration.md#яндекс-метрика)

Обычный `.env` и `.env.example` имеют одинаковую структуру. Для локального запуска выбирайте `PAYMENT_MODE=mock` (имитация без обращения к кассе) или `disabled` (оплата выключена). Production использует `yookassa_live` после завершения мастера. `PAYMENT_RECEIPT_VAT_CODE` задаёт ставку НДС фискального чека ЮKassa в боевом режиме: 6 — без НДС (типично для УСН), 10 — самозанятые (НПД); значение влияет только на чек 54-ФЗ. Все режимы используют обычную интеграцию Telegram без персонального ограничения. Для имитации не нужны другие боты, магазины или файлы окружения. Не переносите локальную БД с mock-заказами в production. Служебные параметры автоматических тестов задаёт CI, в клиентском ENV их нет.

Публичная индексация включается при открытой витрине, `SITE_INDEX_PUBLIC=true` и корректном HTTPS `SITE_ORIGIN` (на production — `PUBLIC_ORIGIN`). Витрину можно индексировать с момента открытия без оплаты. До открытия витрины `robots.txt` запрещает обход всего сайта. В режиме индексации `/robots.txt` ссылается на `/sitemap.xml`. В карте сайта перечислены главная, свидания, день рождения, 8 Марта, 23 Февраля, Валентинов день, Новый год и партнёрская программа. Публичные страницы получают canonical, Open Graph и при разрешённой индексации JSON-LD WebSite/WebPage. Приватные ссылки, кабинет, конструктор, админка и API исключены. При локальном запуске оставляйте индексацию выключенной.
