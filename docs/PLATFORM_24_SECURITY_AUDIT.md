# PLATFORM_24 — Security Audit

1. **Admin Media Deletion TOCTOU (`apps/backend/app/media/router.py`):** Fixed missing `await verify_actor(db, actor)` inside `admin_remove` transaction.
2. **Identity Logout Cookie Flags (`apps/backend/app/identity/router.py`):** Added `httponly=True`, `secure=settings.auth_cookie_secure`, `samesite="strict"` to `delete_cookie` for `COOKIE` and `CHALLENGE`.
3. **Telegram Bot Auth Config (`apps/bot/handlers.py`):** Fixed `available()` reading `os.getenv("TELEGRAM_AUTH_ENABLED")` instead of `settings.telegram_auth_enabled` (which supports `/run/secrets`).
4. **Dependency Audits:** `npm audit --audit-level=moderate` (0 vulnerabilities) and `pip-audit -r apps/backend/requirements.lock.txt --no-deps --disable-pip` (No known vulnerabilities found).
5. **Secrets Scan:** No hardcoded production tokens or credentials found in source, tests, or `.env.example`.
