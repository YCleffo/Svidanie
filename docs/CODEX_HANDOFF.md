# Codex handoff — Svidanie PLATFORM_13

Repository: C:/Users/Yuran/Documents/Programming/Svidanie. Read PROJECT_CONTEXT.md, PLATFORM_12_ACCEPTANCE.md, PLATFORM_13.md, FEATURE_MATRIX.md and PLATFORM_ROADMAP.md. Do not confuse with C:/Platform or MyBots. Preserve all local changes; no reset, clean, commit/push without explicit approval.

## Current checkpoint

Source implements access settings, multi-attachments and custom invitation scenarios. Main Compose project at 8077 remains on stable 0008_payments; source head 0010_invitation_attachments. Existing demo at 8078 was not changed. Both real payments and real Telegram are not verified. The separate integration run and writing the proposed multi-attachment E2E were blocked by the chat tool security layer; run them locally in Codex rather than trying to bypass the block.

## Remaining acceptance gates

1. Run complete quality checks, production Docker build and isolated Compose at a free loopback port with a unique DB/media volume. Use only synthetic identity and guarded mock payments. Never run mutating E2E against primary or demo. Execute all existing Playwright tests including invitation-access.spec.ts.
2. Add multi-attachment E2E: upload three assets; create two ordered references; reject duplicates, >5, mixed legacy/new inputs and foreign/unattached asset IDs; verify edit/reorder, payment pending edit denial, public media membership and PIN/time gating, both assets blocked from deletion/cleanup until invitation removal, then deletion permitted. Force attached media expiry in isolated DB and verify content remains readable. Verify old legacy one-file invitations and migration 0008→0009→0010. Add custom scenario browser E2E with options, free text, skip/decline, and invalid reply rejection.
3. Check database constraints and transaction races (attachment update vs delete/cleanup; invitation payment vs draft edit; concurrent PIN attempts). Verify scheduled timezone handling and expiry. Check Nginx config/route and access cookie behavior in browser. Fix failures rather than weakening tests.
4. Run backup/restore drill on primary DB plus media if populated, then upgrade primary only after gates pass. Keep real payments disabled. Verify readiness, Alembic check, five services and read-only endpoints. Do not alter demo or other projects.
5. Record exact results in PLATFORM_13_ACCEPTANCE.md; update feature matrix and context. Proceed with PLATFORM_14 visual design only after documenting integration outcome. External provider, production and remote CI blockers remain from PLATFORM_12_R1.

## Deferred enhancements

Stronger PIN abuse protection, full drag-and-drop ordering of mixed newly uploaded/existing media, comprehensive accessibility/mobile review, richer template editor, business-specific content, production hardening. All new limits are provisional technical defaults, not approved commercial requirements.

## IMPORTANT — newer confirmed product rules supersede earlier scenario proposals

Read PRODUCT_RULES.md first. Keep birthday, March 8 and other greeting categories. For invitations, recipient alone freely chooses date/time/place/food/activity; creator cannot set or reorder these fields or propose restricted options. Strict personalization-only create/update contract, mode from frozen template, old JSON scenario keys removed in 0011_product_rules. Initial tariff 400 RUB, paid publication valid for exactly 30 days, expired public endpoints return 410. Earlier tasks asking for creator preset choice E2E are superseded: instead verify old input keys are rejected, fixed free choices and both greeting/invitation flows. Test expiry on all public routes including media and unlock; repeat reconciliation cannot extend expiry. Verify 0008→0011 on fresh and populated isolated DB and tariff snapshot retention. Migration 0011 is intentionally one-way; verified pre-upgrade backup required. No need to preserve obsolete scenario write APIs. Do not delete existing data. Legacy first-media storage still exists and can be normalized with a separately validated migration. Current production-like local stack remains unchanged at 0008. Do not treat local tests as full release acceptance.

## PLATFORM_14 checkpoint

Read PLATFORM_14.md. Source head 0012_visual_templates. Run migration 0008→0012 in isolated Compose, including seeded template conflict handling, category visibility and six-theme/five-motion admin roundtrip. Run visual-templates.spec.ts and all regression E2E, inspect actual desktop/mobile screenshots at 320/390/1280 px, verify keyboard/focus and reduced motion. No screenshots or live browser acceptance claimed. Existing src CSS deprecation warning should be investigated upstream without weakening checks. Keep PRODUCT_RULES.md authoritative; no greeting removals, no creator-owned planning. Main site has not been rebuilt or migrated.

## PLATFORM_14_C follow-up

Read PLATFORM_14_C_ACCEPTANCE.md. Ambient source, fresh isolated 0013 schema, admin publishing and public preview browser tests pass. Do not duplicate the engine. Finish authenticated creator save/edit/paid mock publish with exact background snapshot, verify rejected forbidden effects and old paid links, populated migration/restore, real device performance and remote CI. Primary remains 0008; visual project svidanie-ambient-visual on 8080 is separate, with disabled payment/Telegram and temporary test admin accounts. Use only isolated DB for mutation tests. Update remaining release gates before upgrading primary.

## 14_R1 — supersedes earlier pending integration notes

Main 8077 now 0014; canonical attachments implemented, old media/publish API removed. Full local E2E 30/30 including ambient admin, creator paid snapshot, ordered media and PIN/schedule; expiry smoke also passed and wired into CI. Backup restored and synthetic populated metadata migration verified. Do not repeat completed refactor. Remaining release gates: remote CI, uncached build, full media backup/restore with actual files, real device profiling, real Telegram/merchant/fiscal/refund, security and production. Next PLATFORM_15. See PLATFORM_14_R1_ACCEPTANCE.md.

## PLATFORM_15 follow-up

Read PLATFORM_15.md. Source implementation ready for authenticated E2E: new z-analytics.spec.ts plus full existing suite. Anonymous admin access denied, local quality and isolated Docker pass. Full authenticated run was blocked by remote tool; do not treat as passed. Verify 31 E2E, CSV, refund/accounting plan and remaining release gates before deploying 15. Main 8077 still 14_R1. No new migration. Do not mix mock/test revenue with real payments.

## PLATFORM_16 remaining acceptance

Read PLATFORM_16_SECURITY.md, DATA_RETENTION.md and LEGAL_DRAFTS.md. Do not repeat implemented source changes. New privacy.spec.ts contains isolated account deletion and header coverage. Destructive E2E was not executed due to tool security block. Final media refinement needs integration build/test. Validate account deletion races and preserved financial ledger, retention cleanup, rate limits and full authenticated regression; use synthetic fixtures exclusively and do not mutate main. Main 8077 remains 15_R1. Legal texts are internal drafts pending operator facts and legal approval. No new migration.

## PLATFORM_16_R1 final local checkpoint

PLATFORM_16_R1_LOCAL_PASS / RELEASE_GATES_OPEN. Backend 52/52, frontend 19/19, full E2E 43/43, 36 concurrency cases and quotas passed on isolated 8081. Four privacy smoke scripts wired into CI. See PLATFORM_16_SECURITY.md for evidence and outstanding release gates. Next PLATFORM_17; main 8077 remains 15_R1. No new migration, commit or push.

## PLATFORM_17 checkpoint

PLATFORM_17_LOCAL_PASS / RELEASE_GATES_OPEN. Production-style TLS overlay, file secrets and preflight passed on isolated localhost:8443. Python 66/66, Pyright zero diagnostics, database/media backup and recovery drill passed (1 creator, 1 invitation, 1 media file, no orphan). External monitor checks passed. CI backup/recovery step added; remote CI not executed. Public deployment, cert renewal, encrypted off-site backup/schedule, external alerts and OS security/load gates remain open. See PLATFORM_17_OPERATIONS.md. Next PLATFORM_18 integration acceptance. Main 8077 unchanged; no commit/push.

## PLATFORM_18 checkpoint

PLATFORM_18_LOCAL_PASS / EXTERNAL_ACCEPTANCE_OPEN. Migration 0017 preserved 37 orders and 26 ledger events on isolated 8081; guarded test refund intent, provider verification and Telegram startup hardening implemented. Python 73/73, frontend 19/19, full Playwright 43/43, mocked provider lifecycle and identity/media smoke passed. Remote CI and real Telegram/test merchant, public TLS, fiscal, legal and live operations remain unverified; no outbound provider or Telegram network operation was executed. No live refund creation. Main 8077 unchanged, no commit or push. Next PLATFORM_19 release preparation; commercial launch blocked on external gates. See PLATFORM_18_INTEGRATIONS.md.

## PLATFORM_19 final checkpoint

PLATFORM_19_LOCAL_PASS / COMMERCIAL_RELEASE_BLOCKED. Fresh isolated integration 135/135 (73 backend, 19 frontend, 43 Playwright), all additional smoke checks, dependency audits and actionlint pass. Populated financial DB/media recovery matched six table fingerprints and two media files. Owner-requested cleanup removed 24 test containers, 16 volumes, 17 images and five networks; global build cache 9.971 GB reclaimed, 0 B remains. Other projects and primary 8077 preserved. Primary still at 0016; candidate at 0017 requires planned deployment after backup. Remote CI, public infrastructure, external Telegram/payment and legal gates remain open. No commit or push. See PLATFORM_19_RELEASE.md.

## PLATFORM_19_R2 checkpoint

LOCAL_DEPLOY_PASS / COMMERCIAL_RELEASE_BLOCKED. QR sharing, occasion routes, verified reviews and partner referrals implemented. Primary 8077 updated to 0018 after verified database/media backup and restore drill; PostgreSQL container and volumes preserved. Backend 73/73, frontend 19/19, Pyright clean, community smoke pass, isolated E2E 45/47 then public rerun 8/8, primary smoke 12/12. Fresh full authenticated rerun tool-blocked; remote CI not run. No real payments or Telegram. Test stack removed. See docs/PLATFORM_19_R2_COMMUNITY.md.

## PLATFORM_19_R8 checkpoint

PARTIAL / LOCAL_SERVICE_PASS. 95 backend, 21 frontend, 51/60 E2E (9 skipped: admin), 10 service smokes pass; dependency audits clean. Primary backup and isolated upgrade 0018->0020 preserved 12 tables; populated test restore tool-blocked. Both 8077/8079 healthy; primary not migrated, test stack retained. Payout terms, missing admin UI checks and remote CI remain open. See PLATFORM_19_R8_ACCEPTANCE.md.
