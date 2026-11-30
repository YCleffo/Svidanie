# PLATFORM_18 — Telegram and payment-provider integration

## Scope and safety
Source implementation and isolated verification only. No real Telegram API calls, YooKassa HTTP requests, monetary operations or fiscal receipts were made during acceptance. Production is not enabled. Main 8077 is unchanged. Local test uses disposable synthetic accounts and PostgreSQL on 8081.

## Provider contract
Official references:
- https://yookassa.ru/developers/payment-acceptance/after-the-payment/refunds
- https://yookassa.ru/developers/using-api/interaction-format
- https://yookassa.ru/developers/using-api/webhooks
- https://yookassa.ru/developers/payment-acceptance/receipts/54fz/yoomoney/refunds
- https://core.telegram.org/bots/webapps

Payment GET response must match the requested provider ID; method/ID combinations are checked. Existing checkout validation, merchant, currency, amount, metadata and test/live separation retained.

Refund creation is deliberately test-shop-only, separately gated by PAYMENT_TEST_REFUNDS_ENABLED=false by default. New migration 0017_refund_operations persists one full-refund intent per payment with unique operation ID and provider ID. The administrator explicitly confirms POST /api/admin/finance/orders/{order_id}/test-refund. Intent commits before the remote request. Retrying an unknown outcome uses the same key, not a new refund; after the conservative 23-hour local retry window, manual review is required instead of resubmission. Partial or already-refunded payments require manual reconciliation. A known refund ID is read via GET. A canceled or ambiguous operation is not automatically replaced. Repeating the same API route checks the operation; no scheduled outbound refund creation is introduced.

Refund ledger and link revocation occur only after authoritative payment GET confirms the cumulative refunded amount. Pending refund or stale aggregate does not mark the link refunded. The refund.succeeded webhook is a trigger, not evidence: lookup known payment, fetch refund by ID, check payment association, amount/currency and success, fetch original payment and validate cumulative total. Duplicate notifications cannot append duplicate cumulative ledger events. Unknown payment notifications are ignored. Admin reconciliation remains available for provider-observed refunds. No live refund creation endpoint is enabled. Existing live/test separation remains enforced.

Admin UI exposes the new test-provider action only when the effective mode is yookassa_test and the additional flag is enabled. Existing mock refund and manual reconciliation remain available under their prior gates. Status distinguishes pending, succeeded, canceled and review.

## Telegram
When explicitly enabled, the bot checks getMe against configured username before starting polling and notifications. Production WebApp URL must match canonical HTTPS origin. Backend preflight requires configured Telegram username when login is enabled. Telegram retry-after is respected; forbidden delivery stops retries. No exactly-once Telegram delivery guarantee: a crash after delivery and before DB commit may cause duplicate delivery. Actual BotFather setup, WebView on real devices, delivery and blocked-user handling need external validation.

## External acceptance runbook (operator approval required)
1. Prepare a separate publicly reachable HTTPS test deployment with approved domain, externally managed certificates/secrets and test shop; do not use primary 8077 or synthetic CI as the external test target.
2. Configure a dedicated bot using BotFather; set TELEGRAM_BOT_USERNAME, TELEGRAM_WEBAPP_URL to canonical HTTPS account URL, secure cookies and exact AUTH_ORIGINS. Load secret via mounted file. Enable Telegram auth/bot only on this test deployment. Verify getMe, Mini App signed initData, browser login challenge, replay rejection, logout, creator response notification and real Android/iOS/Desktop Telegram WebView.
3. Set PAYMENT_MODE=yookassa_test, test-shop ID and test secret via mounted file; verify effective payment configuration. Set HTTPS webhook URL /api/payments/webhook in merchant settings and subscribe to payment.succeeded, payment.canceled, payment.waiting_for_capture and refund.succeeded. Enable PAYMENT_TEST_REFUNDS_ENABLED only for test shop. Exercise test checkout, cancel, success, repeated callback, timeouts, full refund, external/manual refund reconciliation and duplicate webhook. Check order/refund IDs against merchant records and ledger. Disable flag afterwards. No real money.
4. Before any live checkout, approve fiscalization provider/configuration, legally required receipt fields and tax setup, refund policy, support and legal documents. Actual live refund creation remains disabled; use approved merchant process and verified reconciliation. Do not set PAYMENT_LIVE_APPROVED or PAYMENT_FISCAL_EXTERNAL_CONFIRMED merely to pass a gate. Validate production monitoring and encrypted offsite backups from PLATFORM_17.
5. Release requires remote CI, final migration/backup/restore, independent security review and approved commercial operations. No automatic production switch.

## Local evidence
Migration 0016 to 0017 on populated isolated DB preserved 37 payment orders and 26 ledger rows; refund_operations initially empty, Alembic check clean. MockTransport unit test covers refund POST/GET, idempotency, amount/currency and mismatched refund ID, mode and flag gates. Provider lifecycle smoke uses real PostgreSQL and ASGI with mocked provider calls only: timeout, durable stable key, 3 parallel retries, pending/stale refund rejection, 3 repeated webhooks, one refund ledger event and link revocation. Fresh backend/frontend Docker build and identity/media smoke passed. New lifecycle smoke wired into CI before backup drill. Python 73/73, frontend 19/19, strict Pyright zero errors/warnings, Ruff passed. Browser regression recorded separately below.

Final authenticated Playwright 43/43 PASS on rebuilt isolated stack (74.8 seconds). Existing mock workflows passed; actual test-shop refund UI/network not exercised. Verdict PLATFORM_18_LOCAL_PASS / EXTERNAL_ACCEPTANCE_OPEN. Main 8077 remains previous deployment; no commit/push. Next PLATFORM_19 release preparation, not live launch.
