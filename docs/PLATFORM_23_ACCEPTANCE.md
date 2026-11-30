# PLATFORM_23 — Telegram ecosystem (incremental implementation)

Status: PARTIAL. Local implementation and validation; no production deployment.

## Implemented

- Bot menu, persistent MenuButtonWebApp and command registration at enabled bot startup.
- Preserved browser login challenge and callback confirmation.
- Global Nuxt Telegram SDK initialization and server-verified initData exchange.
- Session-source tracking: fresh signed data can issue a Mini App session; repeated or older signed data can only confirm an existing, matching, unexpired Mini App session. No new session is issued from a replay.
- Mobile fullscreen, viewport, safe/content-safe insets, basic BackButton, ordinary-browser fallback.
- Allowlisted startapp destinations: create, cards, referral, ref_<24 hex>, card_<43 safe chars>.
- Referral start and startapp links integrated with existing opt-in attribution.
- Published-card sharing: owner-only prepared Telegram message, native chat selection on supported clients, generic t.me share fallback and copy link.
- Support and payment support commands resolve existing branding contact. Full ticket workflow is not implemented.
- Notification outbox for first open and live publication/addon payment; scheduled expiry reminder and expiry for newly paid/renewed cards; existing response notifications preserved. User notification preference in account.
- Browser RUB checkout preserved; real RUB checkout disabled for authenticated Mini App sessions until Stars is implemented. Isolated synthetic mock checkout remains available.

## Setup (owner action)

1. Set TELEGRAM_BOT_USERNAME, TELEGRAM_BOT_TOKEN, TELEGRAM_AUTH_ENABLED=true, BOT_ENABLED=true and TELEGRAM_WEBAPP_URL to the intended canonical HTTPS application URL. Never commit tokens. For local tests use an isolated synthetic token and keep BOT_ENABLED=false.
2. In BotFather configure the Main Mini App with that canonical HTTPS origin, then verify profile Open App button. Set Menu Button if needed; enabled bot startup also registers the menu button and commands.
3. Confirm production origin configuration and HTTPS. No localhost URL in a real Telegram WebView.
4. Test in Telegram Android, iOS, Desktop and Web. Verify notification permission and native share sheet, fullscreen and BackButton on each client.

## Remaining

- Telegram Stars (XTR pricing, invoice creation, trusted pre-checkout/successful payment/refund handling, reconciliation, separated accounting and partner attribution).
- Full support ticket threads, operator UI and attachment access.
- Production BotFather configuration and actual Telegram API tests; current local BOT_ENABLED=false, TELEGRAM_AUTH_ENABLED=false, and WEBAPP URL absent.
- Full native UX (theme, haptics, unsaved changes, keyboard behavior, real-device matrix).
- Notification backfill for legacy cards, delivery failure/permission and crash-recovery tests. Telegram send is at-least-once: a crash after external send and before commit can cause a duplicate; event deduplication covers ordinary retries.
- Webhook mode is not introduced; existing polling is preserved. No production release.

## Migration

0022_telegram_session, 0023_telegram_notifications. Both additive; no application data removed. Local Compose is the target for this stage. Keep prior meeting-location and editor changes intact.

## Verified locally

- Backend pytest: 113 passed.
- Frontend Vitest: 27 passed across 12 files.
- Ruff, Nuxt typecheck, ESLint, git diff --check: passed (line-ending warnings only).
- Docker backend/frontend production build: passed.
- Local Compose backend/frontend/postgres/nginx healthy. Alembic head 0023_telegram_notifications.
- Local HTTP 200: /api/health, /api/ready, /api/identity/status, /, /constructor, /account.
- Isolated synthetic Playwright: 2 passed (telegram-miniapp.spec.ts, invitations.spec.ts).
- Global authentication, startapp routing, safe area, reload, cross-context replay rejection and notification preference verified using mock SDK.
- Outbox unique-key deduplication verified against isolated Postgres; no Telegram messages sent.
- Real Telegram devices, Stars and full ticket support remain unverified/not implemented.
