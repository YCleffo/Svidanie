# PLATFORM_19_R8 — final acceptance

VERDICT: PARTIAL / LOCAL_SERVICE_PASS / DEPLOYMENT_GATE_OPEN. Candidate R4–R7 on isolated 8079 at 0020_support_telegram. Primary 8077 remains 0018_community; both readiness endpoints passed. No commit/push, no production provider calls, no test data copied to primary.

## Corrections
- Production Compose overlay explicitly passes PUBLIC_ORIGIN to Nuxt SEO; indexing defaults off.
- Branding write now rechecks administrator active status inside its transaction.
- Backup fingerprints include accounts and platform_branding; older manifests remain verifiable. Restore drill --upgrade tests migrations in a newly restored isolated database and compares hashes of original column projections across twelve tables, allowing only the intentional four added tariff rows.

## Verified evidence
- 95/95 pytest, 21/21 Vitest, Ruff format 109 files, lint/typecheck/Pyright clean, pip check, pip-audit and npm audit report no known vulnerabilities. Production Compose config passes; candidate build and Alembic check pass.
- Full Playwright discovery 60 tests: 51 passed, 9 skipped (no test administrator configured). Authenticated creator tests passed, admin-dependent cases including paid-addons UI, branding save, catalog and analytics remain unverified. Earlier tool blocked admin bootstrap; no attempt to bypass it. No remote CI.
- All ten service smoke scripts passed: identity/media, invitation expiry (6 routes), retention, Nginx rate limits (11 allowed/5 limited), privacy concurrency (36 scenarios), mocked provider refunds, community/referrals, paid addons, custom scenarios, quotas. No live transactions.
- Primary backup C:/Users/Yuran/Documents/Loventra-recovery/R8-primary/svidanie-20261130T090825834339Z verified, restored with 12 matching table fingerprints and no orphan media. Actual primary contained one branding and one tariff row; no accounts, creators, invitations, orders, media or journal entries. Forward migration 0018->0020 and Alembic check passed on restored copy, all 12 old row projections preserved. Primary backend/bot restarted with original containers; no migration of primary.
- Attempted populated candidate backup/restore blocked by tool; not verified in this phase. Candidate retained; test Docker resources not removed to keep remaining acceptance reproducible. Primary update deferred until missing acceptance checks pass or owner explicitly accepts remaining local deployment risk.

## Partner payouts and commercial gates
Current program supports applications, moderation, explicit referral attribution, distinct converted customers, real captures and refund exclusion; no monetary entitlement or transfer. Owner must approve commission basis (first or repeat purchase, publication/addons, gross/net after refunds, rate, attribution and hold period), minimum payout, recipient eligibility/contract, taxation/receipts and payment method. Only after approval implement versioned rules, immutable accrual/reversal and payout ledger, idempotent reconciliation and manual approval; never invent a rate or promise compensation. Existing attribution deletes with account, so durable financial obligations require separately approved retention and legal basis. Legal drafts, genuine Telegram/provider acceptance, fiscalization, actual HTTPS domain/support username, public operations, remote CI remain commercial launch gates.
