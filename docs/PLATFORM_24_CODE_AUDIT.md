# PLATFORM_24 — Code Audit & Cleanup

## Backend Fixes (`apps/backend/`, `apps/bot/`)

1. **`apps/bot/handlers.py`** (`available`): Switched from `os.getenv("TELEGRAM_AUTH_ENABLED", "false")` to `settings.telegram_auth_enabled` so `/run/secrets`-backed configuration is respected identically to `bot/main.py` and `identity/router.py`.
2. **`apps/bot/notifications.py`** (`notification_loop`): Checked `if not creator or not creator.telegram_notifications:` before incrementing `notify_attempts` and scheduling `retry_at`, stopping immediately (`notify_attempts = 5`) instead of burning 5 retries over ~62 minutes for opted-out/missing creators.
3. **`apps/backend/app/media/router.py`** (`admin_remove`): Added `await verify_actor(db, actor)` inside the DB transaction to close the concurrent admin-deactivation TOCTOU window.
4. **`apps/backend/app/identity/router.py`** (`logout`): Added `httponly=True, secure=settings.auth_cookie_secure, samesite="strict"` to `response.delete_cookie(...)` for `COOKIE` and `CHALLENGE` to match `auth/router.py` and `identity/privacy.py`.
5. **`apps/backend/app/invitations/attachments.py`** (`views`): Replaced per-attachment `db.get(MediaAsset, asset_id)` loop (N+1) with a single batched `select(MediaAsset).where(MediaAsset.id.in_(asset_ids))` preserving attachment order.
6. **`apps/backend/app/identity/privacy.py`** & **`apps/backend/app/payments/refund_service.py`**: Removed unreachable `if payload.confirm != "DELETE"` and `if not payload.confirm` branches already enforced by Pydantic `Literal["DELETE"]` and `Literal[True]`.
7. **`apps/backend/migrations/env.py`**: Added explicit imports and metadata assertions for `InvitationAttachment`, `FinanceEvent`, and `RefundOperation`.
8. **Formatting**: Resolved `ruff format --check` drift in `invitations/router.py`, `payments/router.py`, and `tests/test_health.py`.

## Frontend Fixes (`apps/frontend/`)

1. **`apps/frontend/app/pages/constructor.vue`**: Aligned `@media (min-width: 760px)` / `(max-width: 759px)` with `useStableStickyPreview.ts` and `main.css` (`760px`) so mobile preview jump/return links do not remain visible while the sticky 2-column layout is active (`760px–899px`).
2. **`apps/frontend/app/components/ui/LocationMap.client.vue`**: Added a `ResizeObserver` on the map container (disconnected in `onBeforeUnmount`) calling `map?.invalidateSize()` when becoming visible/resized across preview tab switches (`v-show`).
3. **`apps/frontend/app/assets/css/main.css`**: Removed 13 dead CSS selectors (`.hero-copy`, `.hero-action`, `.desktop-break`, `.hero-art`, `.category-grid`, `.how-grid*`, `.category-arrow`, `.how-section`, `.recipient-wrap`, `.footer-contact`) with zero references in `app/` or `e2e/`.

## Infrastructure (`compose.yml`)

- Added `depends_on: postgres: condition: service_healthy` to the `bot` service in `compose.yml`.

## Deferred / Observed Architectural Notes (Not Rewritten)

- Telegram Stars (`XTR`) checkout, bot payment handlers, and full support ticket threads remain unimplemented (documented in `PLATFORM_23_ACCEPTANCE.md`).
- YooKassa/Telegram HTTP calls inside `FOR UPDATE` transactions (`payments/router.py`, `payments/finance_router.py`, `payments/refund_service.py`, `bot/outbox.py`, `bot/notifications.py`) remain bounded by `timeout=15` and preserved to avoid risky transaction-splitting rewrites without full live-provider integration tests.
- `nuxt build` emits Vite 8 `css.devSourcemap` deprecation warning from Nuxt's internal `@nuxt/vite-builder` (not set in `nuxt.config.ts`).
