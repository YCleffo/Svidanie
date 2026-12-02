# Развёртывание на сервере

Это руководство рассчитано на Linux-сервер с Docker Engine, плагином Compose и доменом, который вы контролируете. Для просмотра сайта на своём компьютере используйте [локальный запуск](getting-started.md).

## Что подготовить

- Домен, DNS-запись на сервер и действующий TLS-сертификат этого домена. Внешний порт `443` должен быть доступен. В текущей конфигурации Nginx снаружи принимает HTTPS, а HTTP-порт используется внутри Docker.
- Современный Docker Compose с поддержкой `!override` и `!reset`. Обновите его, если `docker compose config` сообщает об этих тегах как об ошибке. [Установка Compose](https://docs.docker.com/compose/install/linux/)
- Постоянные тома для PostgreSQL и файлов, отдельное хранилище для [резервных копий](data-and-backups.md) и продуманный порядок обновления.
- Согласованные реквизиты, страницы с условиями сервиса и канал поддержки до открытия доступа посетителям.

## Настройте сервер

1. Скопируйте [шаблон настроек](../infrastructure/production.env.example) в отдельный файл на сервере, например `/srv/loventra/production.env`. Ограничьте к нему доступ.
2. Замените значение `PUBLIC_ORIGIN` адресом вашего сайта вида `https://loventra.example`. Используйте только схему и домен без пути или завершающей косой черты. Укажите `SECRET_DIR` и `TLS_CERT_DIR`. Файл конфигурации задаёт также имя Docker-проекта.
3. В папку сертификатов поместите `fullchain.pem` и `privkey.pem`. Настройте обновление сертификата за пределами приложения.
4. В папке секретов создайте файлы `postgres_password`, `telegram_bot_token` и `yookassa_secret_key`. Пароль PostgreSQL должен содержать не менее 24 символов. Для выключенных интеграций соответствующие файлы могут быть пустыми. Проверьте, что контейнеры могут прочитать нужные файлы, а доступ на сервере ограничен. Значение `POSTGRES_PASSWORD=unused-file-secret` в шаблоне используется при чтении конфигурации Compose. Пароль берётся из файла.
5. Оставьте оплату, Telegram, Stars и индексацию выключенными для первого запуска. Подключайте их по отдельности после проверки нужной функции. [Интеграции](integrations.md)

Запустите из корня репозитория, подставив путь к своему файлу. Пример использует имя проекта `loventra`. Используйте одно имя проекта во всех командах, которые относятся к этому стенду.

```bash
docker compose --env-file /srv/loventra/production.env -p loventra -f compose.yml -f compose.production.yml config --quiet
docker compose --env-file /srv/loventra/production.env -p loventra -f compose.yml -f compose.production.yml up -d --build --wait
docker compose --env-file /srv/loventra/production.env -p loventra -f compose.yml -f compose.production.yml ps
```

При старте сервер проверяет HTTPS-настройки и секрет PostgreSQL, затем применяет миграции. Откройте сайт и проверьте `/healthz` и `/api/ready` по вашему HTTPS-адресу. Для создания администратора используйте те же параметры Compose:

```bash
docker compose --env-file /srv/loventra/production.env -p loventra -f compose.yml -f compose.production.yml exec backend python -m app.auth.bootstrap admin
```

## Обновление и контроль состояния

Перед обновлением сохраните копию PostgreSQL и медиа, проверьте восстановление на отдельном стенде и запланируйте время работ. После обновления проверьте статус контейнеров, готовность API, вход и открытие приглашения. Замена образа сама по себе не отменяет уже применённую миграцию PostgreSQL.

При обновлении TLS-сертификата проверьте конфигурацию Nginx и перечитайте её с теми же параметрами Compose:

```bash
docker compose --env-file /srv/loventra/production.env -p loventra -f compose.yml -f compose.production.yml exec nginx nginx -t
docker compose --env-file /srv/loventra/production.env -p loventra -f compose.yml -f compose.production.yml exec nginx nginx -s reload
```

Скрипт мониторинга проверяет состояние сайта, готовность API и срок действия TLS-сертификата. С параметром `--backup-dir` он также проверяет возраст последней копии. Запускайте его регулярно с доверенной машины. [Скрипт мониторинга](../scripts/ops/monitor.py) · [Резервные копии](data-and-backups.md)

[К оглавлению](README.md)
