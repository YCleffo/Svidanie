# Развёртывание Lovrenta

Подготовьте Linux-сервер с Docker Engine и Compose с поддержкой `!reset` и `!override`. Настройте DNS для `lovrenta.ru` на сервер, откройте входящий TCP 443 и получите сертификат для домена. Nginx Compose принимает HTTPS на опубликованном порту. Выпуск и продление сертификата выполняются средствами сервера.

Скопируйте [шаблон](../infrastructure/production.env.example) в `/srv/lovrenta/production.env`. Укажите `PUBLIC_ORIGIN=https://lovrenta.ru`, а в `TLS_CERT_DIR` положите `fullchain.pem` и `privkey.pem`. В `SECRET_DIR` подготовьте файлы `postgres_password`, `telegram_bot_token`, `yookassa_secret_key` и `payment_credentials_key`. Для выключенных интеграций оставьте соответствующие файлы пустыми. Для управления токеном Telegram и ключами ЮKassa через админку один раз создайте ключ Fernet в файле `payment_credentials_key` (`openssl rand -base64 32 | tr '+/' '-_'`). Файлы `telegram_bot_token` и `yookassa_secret_key` при новой установке оставьте пустыми. Не меняйте и не теряйте этот ключ: он нужен для восстановления зашифрованных настроек. Храните резервную копию отдельно от БД. Ограничьте права на хосте и проверьте доступ сервисного пользователя к нужным файлам.

Пример команд для **нового** проекта `lovrenta`. При обновлении используйте текущее имя существующего проекта, чтобы Compose подключил его тома.

```bash
docker compose -p lovrenta --env-file /srv/lovrenta/production.env -f compose.yml -f compose.production.yml config --quiet
docker compose -p lovrenta --env-file /srv/lovrenta/production.env -f compose.yml -f compose.production.yml up -d --build --wait
docker compose -p lovrenta --env-file /srv/lovrenta/production.env -f compose.yml -f compose.production.yml ps
curl --fail https://lovrenta.ru/healthz
curl --fail https://lovrenta.ru/api/ready
```

После миграций откройте домен: публичные страницы перенаправляются на `/setup`, пользовательские API возвращают 503. Создайте первого администратора командой `docker compose -p lovrenta --env-file /srv/lovrenta/production.env -f compose.yml -f compose.production.yml exec backend python -m app.auth.bootstrap admin`, задайте пароль и войдите в мастер. Подключите бота и ЮKassa, при желании настройте Яндекс Метрику (см. [инструкцию](administration.md#яндекс-метрика)), проверьте реквизиты документов, webhook, договор и фискализацию, подтвердите готовность. Только успешное завершение мастера открывает сайт. При обновлении существующей установки без записи инициализации также потребуется пройти мастер. Проверьте реальные операции после открытия сервиса перед публичным анонсом. Включайте `SITE_INDEX_PUBLIC` после проверки канонических ссылок, robots.txt и sitemap.

Перед обновлением остановите пишущие сервисы и сохраните [проверенную копию](data-and-backups.md). После обновления проверьте статус, готовность API, журналы и открытие приглашения. После замены сертификата выполните `exec nginx nginx -t` и `exec nginx nginx -s reload` с теми же параметрами Compose.

```bash
python scripts/ops/monitor.py https://lovrenta.ru --backup-dir /srv/backups/lovrenta --project lovrenta
```

## Контроль эксплуатации

Контейнеры backend и bot проверяют не только доступность процесса. Backend проверяет готовность БД и свежесть успешных проходов очистки медиа, сессий, сверки платежей и обработки Stars. Бот проверяет успешный ответ getUpdates и выполнение фоновых циклов уведомлений и истории Stars. До завершения установки бот проверяет цикл мастера и доступность polling без обработки очереди. После завершения запускаются обычные обработчики. При ротации токена того же бота старый polling останавливается и загружается новая версия. `unhealthy` требует проверки журналов и причины сбоя; политика restart не перезапускает контейнер автоматически только из-за состояния unhealthy.

Для внешнего контроля запускайте `python scripts/ops/monitor.py https://lovrenta.ru --backup-dir /srv/backups/lovrenta --project lovrenta --docker-health` по расписанию с оповещением при ненулевом коде выхода. Проверка TLS использует доверенный сертификат и не принимает перенаправления за успешный ответ. Для периодической полной проверки файлов добавляйте `--verify-backup`. Доступ к Docker предоставляет широкие полномочия; этот скрипт запускается оператором на сервере, не из веб-интерфейса.

После запуска публичного HTTPS-сайта и включения индексации проверьте `/robots.txt`, `/sitemap.xml`, canonical и X-Robots-Tag. Добавьте подтверждённый домен в Google Search Console и Яндекс Вебмастер и отправьте sitemap.xml. Это не гарантирует немедленного появления в поиске; не отправляйте приватные ссылки открыток на индексацию.
