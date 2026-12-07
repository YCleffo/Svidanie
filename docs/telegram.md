# Telegram и Mini App

Lovrenta использует Telegram для входа авторов, запуска Mini App, отправки открыток и уведомлений об ответах. Для сайта и Mini App используйте один бот в пределах каждого окружения. Для polling запускайте одну копию бота и отключите webhook.

Контейнер bot получает обновления через исходящие HTTPS-запросы Bot API и отправляет ответы через тот же API. Mini App открывает HTTPS-адрес Lovrenta. Для polling контейнеру достаточно исходящего доступа к Telegram. [Bot API](https://core.telegram.org/bots/api#getting-updates).

Настройте приложение и кнопку меню в [BotFather](https://t.me/BotFather). На сервере задайте TELEGRAM_WEBAPP_URL=https://lovrenta.ru/account, TELEGRAM_BOT_USERNAME без @, токен в файле секрета и включите TELEGRAM_AUTH_ENABLED и BOT_ENABLED. После запуска проверьте профиль, главное Mini App, меню, команды и webhook.

```bash
docker compose exec -T bot python -m bot.diagnostics
```

## Изолированный стенд сайта и ЮKassa

Подготовьте отдельного бота основной сети Telegram, ngrok и разрешённый Telegram user ID. В локальном .env заполните TELEGRAM_TEST_BOT_TOKEN, TELEGRAM_TEST_USER_ID, TELEGRAM_TEST_ORIGIN и NGROK_AUTHTOKEN. Origin берётся из HTTPS-адреса туннеля.

```powershell
.\.venv\Scripts\python.exe scripts/ops/telegram_test.py doctor
.\.venv\Scripts\python.exe scripts/ops/telegram_test.py identify
.\.venv\Scripts\python.exe scripts/ops/telegram_test.py start
.\.venv\Scripts\python.exe scripts/ops/telegram_test.py logs
.\.venv\Scripts\python.exe scripts/ops/telegram_test.py stop
```

В отдельном терминале держите запущенным scripts/ops/telegram_test.py tunnel. Стенд использует проект svidanie-telegram-test, порт 18082 и выделенную БД. По умолчанию оплата выключена; владелец тестового стенда может заполнить ключи ЮKassa в его админке, либо в локальном .env по [руководству по платежам](payments.md). Скрипт сохраняет независимый ключ шифрования в .env.telegram-test. Stars и имитация оплаты отключены. Для платежей ЮKassa используйте обычный браузер, не Mini App.

Если ngrok выдал новый HTTPS-адрес, передайте его команде start --origin https://<домен-ngrok>. Для первого входа в админку создайте отдельного администратора командой docker exec -it svidanie-telegram-test-backend-1 python -m app.auth.bootstrap test-admin и откройте /admin/login на HTTPS-адресе стенда. Проверьте вход, создание открытки, заказ, подтверждение оплаты, открытие ссылки получателем, ответ и уведомление. Для проверки новых платежей используйте новые черновики.

## Изолированная тестовая сеть Telegram Stars

Откройте отдельный [Test Server Telegram](https://core.telegram.org/bots/features#dedicated-test-environment), создайте тестовый аккаунт и бота через BotFather в этой сети. Не используйте токен обычного Telegram-бота. Заполните в .env:

```dotenv
TELEGRAM_STARS_TEST_BOT_TOKEN=
TELEGRAM_STARS_TEST_USER_ID=
TELEGRAM_STARS_TEST_ORIGIN=
```

Запустите туннель к порту 18083 в отдельном терминале. Используйте другой HTTPS-адрес, чем у стенда сайта.

```powershell
.\.venv\Scripts\python.exe scripts/ops/telegram_test.py tunnel --stars
.\.venv\Scripts\python.exe scripts/ops/telegram_test.py identify --stars
.\.venv\Scripts\python.exe scripts/ops/telegram_test.py doctor --stars
.\.venv\Scripts\python.exe scripts/ops/telegram_test.py start --stars
```

Скрипт использует отдельный проект svidanie-stars-test, БД svidanie_stars_test, отдельные образы и /test/ в Bot API. YooKassa здесь отключена. Оплата XTR и возвраты доступны только разрешённому тестовому аккаунту. Настройте Mini App тестового бота через BotFather и откройте её внутри клиента тестовой сети. Проверьте создание счёта, оплату, возврат, повторные события и восстановление после разрыва связи. Для остановки используйте stop --stars; данные стенда сохраняются.

[Платежи](payments.md) · [Автоматические проверки](testing.md)

### Отложенная отправка открыток

Для доставки нужен активный бот и единственный публичный HTTPS-origin (`AUTH_ORIGINS`), одинаковый для backend и bot. Бот принимает `/start delivery_…`, предлагает явное согласие, привязывает конкретный приватный чат и позволяет отказаться. Нельзя отправлять по произвольному username или Telegram ID. Очередь хранится в PostgreSQL, обрабатывается существующим outbox-циклом. Повтор разрешён только при явном Telegram RetryAfter; неоднозначный результат или сбой после начала отправки переводит запись в `uncertain`. Задержка более часа приводит к отказу от доставки. При тестировании используйте изолированный стенд и тестовый аккаунт.

При включённом совместном согласовании первоначальный ответ уведомляет автора о предложении, а последующие действия получателя ставят уведомления в существующий outbox с ключом версии. Уведомления автору учитывают его настройки. Получатель проверяет новое предложение по исходной ссылке; автоматическая доставка ему уведомлений о переговорах пока не предусмотрена.

Напоминания о встречах обрабатываются существующим outbox-циклом бота. Перед отправкой проверяются владелец, настройка уведомлений, версия согласования, срок действия ссылки и время встречи. Восстановление процесса не повторяет уже начатую отправку; состояние uncertain требует проверки. Получателю доступны календарные напоминания.
