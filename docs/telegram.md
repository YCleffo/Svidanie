# Telegram и Mini App

Lovrenta использует Telegram для входа авторов, запуска Mini App, отправки открыток и уведомлений об ответах. Для сайта и Mini App используйте один бот в пределах каждого окружения. Для polling запускайте одну копию бота и отключите webhook.

Контейнер `bot` запускает обработчики Lovrenta на aiogram. Он получает обновления через исходящие HTTPS-запросы к облачному Bot API Telegram, читает и обновляет записи Lovrenta в PostgreSQL и отправляет ответы через тот же API. Mini App открывает публичный HTTPS-адрес Lovrenta. Для polling контейнеру достаточно исходящего доступа к Telegram. [Документация Telegram Bot API](https://core.telegram.org/bots/api#getting-updates)

Настройте приложение и кнопку меню в [BotFather](https://t.me/BotFather). На сервере задайте `TELEGRAM_WEBAPP_URL=https://lovrenta.ru/account`, `TELEGRAM_BOT_USERNAME` без `@`, токен в файле секрета и включите `TELEGRAM_AUTH_ENABLED` и `BOT_ENABLED`. После запуска проверьте фактический профиль, главное Mini App, меню, команды и webhook.

```bash
docker compose exec -T bot python -m bot.diagnostics
```

## Изолированный тест на устройстве

Подготовьте отдельного бота, ngrok и разрешённый Telegram user ID. В локальном `.env` заполните `TELEGRAM_TEST_BOT_TOKEN`, `TELEGRAM_TEST_USER_ID`, `TELEGRAM_TEST_ORIGIN` и `NGROK_AUTHTOKEN`. Origin берётся из HTTPS-адреса туннеля.

```powershell
.\.venv\Scripts\python.exe scripts/ops/telegram_test.py doctor
.\.venv\Scripts\python.exe scripts/ops/telegram_test.py identify
.\.venv\Scripts\python.exe scripts/ops/telegram_test.py start
.\.venv\Scripts\python.exe scripts/ops/telegram_test.py logs
.\.venv\Scripts\python.exe scripts/ops/telegram_test.py stop
```

В отдельном терминале держите запущенным `scripts/ops/telegram_test.py tunnel`. Стенд использует проект `svidanie-telegram-test`, порт `18082`, выделенную базу и оплату mock. Stars выключены. Проверьте вход с сайта, запуск из меню, авторизацию внутри Telegram, создание и публикацию, открытие гостем и доставку ответа автору. Для проверки отправки и уведомлений откройте диалог с ботом на каждом тестовом аккаунте.

Если ngrok выдал новый HTTPS-адрес, передайте его команде `start --origin https://<домен-ngrok>`. Для первого входа в админку создайте отдельного администратора командой `docker exec -it svidanie-telegram-test-backend-1 python -m app.auth.bootstrap test-admin` и откройте `/admin/login` на HTTPS-адресе стенда. Для создания открытки перейдите в конструктор и войдите как автор через тестового бота. В кабинете автора создайте заказ и нажмите «Подтвердить тестовую оплату», затем скопируйте ссылку и проверьте её в отдельном браузерном сеансе. Тестовый заказ появится в `/admin/payments`.

[Платежи Stars](payments.md#telegram-stars) · [Автоматические проверки](testing.md)
