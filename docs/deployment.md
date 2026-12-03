# Развёртывание Lovrenta

Подготовьте Linux-сервер с Docker Engine и Compose с поддержкой `!reset` и `!override`. Настройте DNS для `lovrenta.ru` на сервер, откройте входящий TCP 443 и получите сертификат для домена. Nginx Compose принимает HTTPS на опубликованном порту. Выпуск и продление сертификата выполняются средствами сервера.

Скопируйте [шаблон](../infrastructure/production.env.example) в `/srv/lovrenta/production.env`. Укажите `PUBLIC_ORIGIN=https://lovrenta.ru`, а в `TLS_CERT_DIR` положите `fullchain.pem` и `privkey.pem`. В `SECRET_DIR` подготовьте файлы `postgres_password`, `telegram_bot_token` и `yookassa_secret_key`. Для выключенных интеграций оставьте соответствующие файлы пустыми. Ограничьте права на хосте и проверьте доступ сервисного пользователя к нужным файлам.

Пример команд для **нового** проекта `lovrenta`. При обновлении используйте текущее имя существующего проекта, чтобы Compose подключил его тома.

```bash
docker compose -p lovrenta --env-file /srv/lovrenta/production.env -f compose.yml -f compose.production.yml config --quiet
docker compose -p lovrenta --env-file /srv/lovrenta/production.env -f compose.yml -f compose.production.yml up -d --build --wait
docker compose -p lovrenta --env-file /srv/lovrenta/production.env -f compose.yml -f compose.production.yml ps
curl --fail https://lovrenta.ru/healthz
curl --fail https://lovrenta.ru/api/ready
```

Проверьте реквизиты и опубликуйте действующие юридические редакции в [админке](administration.md). Настройте меню [Telegram](telegram.md) на `https://lovrenta.ru/account`, выполните тест входа и проверки [платежей](payments.md) перед включением соответствующих переключателей. Включайте `SITE_INDEX_PUBLIC` после проверки канонических ссылок, robots.txt и sitemap.

Перед обновлением остановите пишущие сервисы и сохраните [проверенную копию](data-and-backups.md). После обновления проверьте статус, готовность API, журналы и открытие приглашения. После замены сертификата выполните `exec nginx nginx -t` и `exec nginx nginx -s reload` с теми же параметрами Compose.

```bash
python scripts/ops/monitor.py https://lovrenta.ru --backup-dir /srv/backups/lovrenta --project lovrenta
```
