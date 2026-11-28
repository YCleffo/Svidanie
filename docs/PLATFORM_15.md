# PLATFORM_15 — Administration and analytics

Date: 2026-11-28. Verdict PLATFORM_15_PARTIAL.

## Implemented
- Admin overview now shows actual database-backed metrics rather than outdated demo copy. Reporting window 7–90 UTC days (UI 7/30/90); confirmed live and test gross payment totals, order counts and daily series; outstanding pending/review orders across all time; total registered creators.
- Invitation funnel uses retained invitations created in the period and current lifecycle state. Counts published/revoked, opened, accepted, declined and completed greetings. Deleted invitations are excluded. This is not an immutable event ledger or a conversion-by-event-date report.
- Gross amount is based on successful order amount and verified status update time. Mock and provider-test orders are never mixed with live revenue. No commissions or refunds deducted; not net revenue, settlement or accounting statements. CSV exports numeric daily aggregates in kopecks.
- Admin creators: UUID search, pagination, invitation/order/session counts without Telegram IDs, names, private messages or session secrets; administrator can revoke current sessions with same-origin checks, confirmation and audit event. Does not permanently block future logins.
- Admin invitation and payment APIs now return paginated items/total with status and creator filters; payment also filters mode. Frontend offers status/mode and pagination; existing revoke, tariff and payment refresh controls retained.
- No new migration; schema remains 0014. Product rules remain unchanged.

## Verified
Linux Ruff lint/format (84 files), strict Pyright 0 errors/warnings, Pytest 46/46. ESLint, TypeScript, Vitest 17/17 and production frontend build pass. Fresh isolated Docker project svidanie-ci on 8079 built successfully; five services healthy, Alembic check clean. Readiness/admin login 200; anonymous analytics, creators, payments and invitations 401.
New z-analytics.spec.ts tests synthetic paid order deltas, live/test isolation, funnel, filters and session revocation. Full authenticated Playwright launch blocked by remote tool security; not executed. Main 8077 remains previously accepted PLATFORM_14_R1, not redeployed.
Earlier PLATFORM_14_R1 30/30 E2E is historical, not evidence for new stage.

## Remaining
Run full 31-case E2E and expiry smoke in isolated CI. Verify actual live-mode aggregation using synthetic database fixtures, CSV and analytics accessibility, large data/index performance, pagination race behavior and complete lifecycle reports. Add immutable accounting/refund ledger, reconciliation of provider refunds and explicit authorized refund workflow with idempotency, fiscalization, audit, access controls and test-provider verification. No actual refund capability or net revenue claimed. Production security, external Telegram/merchant, uncached build and media-file restore remain open.
