# PLATFORM_14_R1 — canonical product consolidation

Date: 2026-11-28. Executed locally on Cucumber. Verdict: PLATFORM_14_R1_LOCAL_PASS; commercial release gates remain open.

## Canonical implementation
- Migration 0014_canonical_attachments transfers former first attachment into invitation_attachments at position 0, verifies reference count, rejects duplicate legacy references and drops obsolete invitations.media_id column/index. Remaining positions 1–4 preserved. No media file or user record deleted. Restore pre-upgrade backup to roll back.
- Only media_ids input, ordered attachments response, and public /media/{asset_id} route. Legacy media_id input, singular media response, unqualified public media route and obsolete direct /publish route removed. Payment reconciliation remains sole publication mechanism.
- Existing recipient-owned planning, greeting categories, optional PIN/schedule, backgrounds, initial 400 RUB tariff and 30-day paid validity preserved.
- Extended E2E validates UI save/edit and paid background roundtrip, ordered attachments, ownership, deletion guards and immutable paid expiry. Added isolated expiry smoke to CI after E2E.

## Evidence
- Windows Pytest 44/44; Linux cached quality image Ruff lint/format (81 files), strict Pyright 0 errors/warnings and Pytest 44/44. ESLint/typecheck, Vitest 17/17 and production build successful. Existing upstream css.devSourcemap deprecation remains.
- Fresh isolated project svidanie-identity-test at 8079: all services healthy, 0014 head, Alembic check clean. Synthetic identity and mock payments only; media and identity smoke pass. Full Playwright suite 30/30, no skips. Additional expiry smoke: all six public routes return 410. No real payments or Telegram network.
- Main pre-upgrade database backup: ../Svidanie-backups/pre-14-r1-20261128-213031.dump (33863 bytes), SHA256 4F4EEBC442955C35C87D81136AECE9779ACAC1608D9CD5244D05ACB978D0D425. Successfully restored to recovery_r1 at 0008. Main creator/invitation/media/payment tables empty before and after upgrade. Main media directory 4 KiB, no media records.
- Added synthetic legacy invitation and first media metadata to recovered 0008 database, migrated to 0013, added second attachment, migrated to 0014, clean Alembic check. Verified preserved reference order 0/1, message, original token, old background none and non-null expiry. This checks populated metadata, not recovery of actual media binaries.
- Main stack rebuilt and upgraded 0008 -> 0014. All five services running, Alembic current/check clean. HTTP 200 on /, /constructor, /account, /admin/login, /healthz, /api/ready, /api/catalog, /api/payments/config. Payment disabled/unavailable, tariff 40000 kopecks, validity 30 days. Bot and Telegram auth disabled.

## Boundaries
No commit/push; remote CI not executed. Dependency audits not repeated in this stage. No uncached/wheelhouse-independent build, actual provider delivery, fiscalization, refund operations, production security review, real-device profiling or populated media-file restore verified. Existing demo stacks at 8078/8080 not redeployed; primary 8077 is now reference. No other projects changed. Next proposed stage PLATFORM_15 admin and aggregate analytics.
