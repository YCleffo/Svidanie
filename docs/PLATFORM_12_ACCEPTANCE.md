# PLATFORM_12 — acceptance evidence

Date: 2026-11-28. Actual executed checks, not inferred from earlier reports.

## Quality
Windows: Ruff lint and format (68 files), Pytest 35/35, pip check clean. Linux cached quality image: Ruff, strict Pyright 0 errors/warnings, Pytest 35/35; pip-audit before additional test found no known dependency vulnerabilities. Initial Linux Ruff cache permission error resolved by using RUFF_CACHE_DIR=/tmp/ruff-cache. Frontend ESLint, Nuxt typecheck, Vitest 11/11, npm audit 0 vulnerabilities. Docker production build successful using local build cache.

## Isolated integration
New svidanie-identity-test project, loopback 8079, synthetic identity and guarded mock payments. Five services healthy; 0008_payments at head, Alembic check no drift. MEDIA_SMOKE_PASS, IDENTITY_SMOKE_PASS, Playwright 16/16. Includes concurrent checkout, same-order retry, amount snapshot, cancellation/retry, unauthorized access, payment gating, media attachment, publication, recipient response and revocation. No real provider or Telegram calls. Isolated containers/network/volumes removed; pre-existing primary/demo preserved.

## Backup and migration
Backup: ../Svidanie-backups/pre-payments-20261128-202619.dump (28,362 bytes).
SHA256: 1C66ED18AF305CC9E3A087B2F44B90B2E26936D2BACF09A5C58106F53C4C75B5.
Restored into recovery_0007 in isolated PostgreSQL, migrated 0007 to 0008, Alembic check clean, all 13 original table row counts unchanged. Existing accounts, creators, invitations and media tables were empty; seeded branding, categories, templates and versions preserved by count. This is not a populated-data integrity or media restore drill. Primary then updated successfully. Five services running; main schema 0008 at head; no drift. HTTP /, /constructor, /admin/payments, /healthz, /api/ready and /api/payments/config 200; anonymous admin payments API 401; PAYMENT_MODE=disabled, live approvals and bot disabled.

## Outstanding
- Actual YooKassa test/live, SBP, real webhook and Telegram are unverified; no credentials supplied.
- Full worker restart/network failure and real provider replay/reconciliation exercises still required; mock concurrent and repeat requests passed.
- Clean uncached build without wheelhouse not executed; remote CI not verified (no push, gh CLI absent).
- No automated refund handling, external fiscal integration proof, production security review or full populated media/data restoration.
- Current Git remains uncommitted; release and business approval not granted.

Verdict: PLATFORM_12_R1_PARTIAL overall, local acceptance passed. Continue development without live payments; retain external/release blockers.
