# Lovrenta

Lovrenta позволяет создавать интерактивные открытки и приглашения, публиковать их по ссылке и получать ответы гостей. Канонический публичный адрес проекта — https://lovrenta.ru.

Nuxt, Vue, TypeScript и Tailwind CSS обслуживают интерфейс. FastAPI и SQLAlchemy работают с PostgreSQL. Alembic управляет схемой, бот aiogram обрабатывает события Telegram, а Nginx принимает браузерные запросы.

## Быстрый запуск

Установите Docker с Compose. В корне проекта скопируйте шаблон настроек в `.env` и укажите собственный `POSTGRES_PASSWORD` для новой базы.

```powershell
Copy-Item .env.example .env
docker compose up -d --build --wait
docker compose ps
```

Откройте [локальный сайт](http://127.0.0.1:8077). Пример настроек оставляет Telegram и платежи выключенными.

Production использует внешний TLS на системном Nginx и проверенные образы из приватных пакетов GHCR. Первоначальную настройку и включение автоматического CD выполняйте по [серверному руководству](docs/deployment.md).

- [Оглавление документации](docs/README.md)
- [Управление Docker](docs/DOCKER.md)
- [Разработка и проверки](docs/development.md)
- [Развёртывание](docs/deployment.md)
- [Резервное копирование](docs/data-and-backups.md)
