# PLATFORM_08 — Telegram identity

Separate creator accounts and cookies; admin credentials and sessions remain independent.
Browser flow: random five-minute challenge, explicit private bot confirmation, browser-only HttpOnly secret, single-use consume, hashed tokens in PostgreSQL. Never share a login link with another person. Mini App: server HMAC validation of initData, 5-minute freshness, replay protection, identity upsert by Telegram ID. Seven-day creator sessions, logout revocation. No OIDC implementation yet.
Configuration: TELEGRAM_AUTH_ENABLED=true, BOT_ENABLED=true, TELEGRAM_BOT_TOKEN, TELEGRAM_BOT_USERNAME (without @), TELEGRAM_WEBAPP_URL=https://your-domain/account. Production needs HTTPS, AUTH_COOKIE_SECURE=true, AUTH_ORIGINS set to actual origin, and bot configured through BotFather. Never commit tokens. Disabled by default.
References: https://core.telegram.org/bots/webapps and https://core.telegram.org/bots/telegram-login.
No real Telegram credentials supplied. External Telegram and WebView behavior must be tested before production.
