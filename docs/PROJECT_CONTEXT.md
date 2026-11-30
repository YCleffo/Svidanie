# Svidanie — recovered project context

Recovered 2026-11-28 from repository source, PLATFORM_02–12 documents and local Compose inspection. This is a reconstruction, not the original conversation.

## Product boundaries
Independent mobile-first invitation/greeting platform. Technical name Svidanie is not a final brand. No competitor source, assets, tracking identifiers or text reused. Public recipients need no account. Creators use Telegram identity; administrators have separate password sessions. Brand, categories, templates and publication tariff are managed in admin. Commercial scope and price remain unapproved.

## Architecture
Nuxt 4 / Vue / TypeScript / Tailwind 4; Python 3.13 / FastAPI / SQLAlchemy / Alembic / PostgreSQL 18; aiogram bot; Nginx; Docker Compose. Original UI and controlled renderer. Private media volume with HEIF/Pillow and FFmpeg normalization. Publication uses a frozen snapshot, opaque bearer token, one optional media asset, first valid recipient response, revocation and notification outbox.

## History
01 foundation; 02 architecture; 03 UI system; 04 constructor/recipient preview; 05 admin authentication; 06 branding; 07 admin and audit; 08 Telegram creator identity; 09 media; 10 template versions; 11 invitations; 12 payments.
See individual PLATFORM documents for historical acceptance evidence and limitations.

## Current state at initial recovery
Primary stack at 127.0.0.1:8077, migration 0007_invitations. Separate pre-existing payment demo at 127.0.0.1:8078, migration 0008_payments; Alembic check clean. Source contains payment implementation. Prior stages 09–11 report local acceptance; 12 lacked a final acceptance report at recovery.
Git main initially at 8f321d6; extensive uncommitted source. Do not reset, clean or push without approval. Do not include .env, wheel binaries, backups or competitor captures.

## External blockers
Real Telegram, merchant credentials, public HTTPS, SBP/live payment, fiscal solution, refund procedures, production hardening and remote CI are not verified. Keep real payments disabled. Never use primary or pre-existing demo database for mutation tests.


## Current state after PLATFORM_12_R1
Primary and demo are at 0008_payments. Main readiness is 200; payment mode disabled. Fresh isolated 16/16 E2E, 35/35 backend and 11/11 frontend unit tests passed. Primary DB backup restored and migrated successfully in isolation. See PLATFORM_12_ACCEPTANCE.md for evidence and limitations. Temporary test stack removed. Local development can continue; external/release gates remain open.

## Current development after PLATFORM_13
Source head 0010_invitation_attachments, main Docker still 0008_payments. Added PIN, scheduled opening, five mixed media attachments, custom invitation question/acceptance text and preset choices. Local quality 41 backend + 13 frontend tests, strict type checks and production frontend build passed. New integration checks deferred to Codex; no live migration. Read PLATFORM_13.md and CODEX_HANDOFF.md for the checkpoint. PLATFORM_14_A visual polish started independently.

## Confirmed product correction (2026-11-28)
Keep all occasions and greetings. Meeting invitation details are owned by the recipient, not configurable by creator. See PRODUCT_RULES.md. Source head 0011_product_rules, provisional initial tariff 400 RUB, 30-day paid-link expiry. Main stack unchanged at 0008 pending isolated migration/acceptance. Earlier custom question order and predefined options are superseded.

## PLATFORM_14 checkpoint
Source head 0012_visual_templates. Six palettes, five motion styles, three added templates, responsive/accessibility polish. 42 backend and 15 frontend tests, strict quality and production build pass. Browser/E2E and database acceptance pending; primary remains 0008. Next independent scope: PLATFORM_15 admin/analytics. See PLATFORM_14.md and CODEX_HANDOFF.md.

## PLATFORM_14_C checkpoint
Source head 0013_ambient_backgrounds. Ambient renderer, template policy, creator configuration and event fountains added. Isolated visual demo on 8080 retained with payments and Telegram disabled. Main 8077 stays 0008. 44 backend, 17 frontend and 16 isolated browser tests passed. See PLATFORM_14_C_ACCEPTANCE.md. Full authenticated payment/publication, populated migration and real device verification pending.

## PLATFORM_14_R1 checkpoint
Main 8077 upgraded to 0014_canonical_attachments. Unified attachment storage/API; removed obsolete direct publish route. Fresh full regression 44 backend + 17 frontend + 30 E2E, media/identity and six-route expiry smoke PASS. Verified backup restore and synthetic populated metadata migration. Payments/Telegram disabled on main. See PLATFORM_14_R1_ACCEPTANCE.md. Next PLATFORM_15. Existing demo stacks remain older builds; do not use as acceptance evidence.

## PLATFORM_15 checkpoint
Added admin analytics, gross live/test separation, daily CSV, retained invitation funnel, creator management/session revocation, paginated invitation/payment lists. 46 backend + 17 frontend tests, strict checks and fresh isolated Docker pass. Authenticated E2E blocked; main 8077 remains accepted 14_R1. See PLATFORM_15.md. No real payment/refund actions.

## PLATFORM_15_R1 visual checkpoint (2026-11-29)
Reworked background motion after checking sibling audit HTML/CSS; measured layer height, three snow depth bands, larger 36–64px decorative shapes. Vitest 18/18 and targeted E2E 16/16 pass. Preview 8079 on isolated svidanie-ci; main unchanged. Financial/refund acceptance remains pending. See PLATFORM_15_R1.md.

## PLATFORM_15_R1 financial checkpoint
Main Loventra 8077 now 0016_finance_ledger. Append-only finance ledger, gross/refund reporting, admin reconciliation and guarded mock full refunds implemented. 51 backend + 19 frontend + 41 E2E pass, identity/media/expiry smoke and backup restore pass. Real refund initiation and external provider/fiscal tests deferred. See PLATFORM_15_R1.md; next PLATFORM_16. Latest changes not pushed.

## PLATFORM_16 security checkpoint
Source: account deletion with explicit confirmation, expiry cleanup for sessions/challenges/replays, proxy rate limits/security headers/private no-store, media quota precheck and body timeout. 52 backend, 19 frontend, 22 public E2E cases pass; npm/pip audits clean. Authenticated destructive deletion test blocked by remote tool; final media build and full regression pending. Main 8077 remains 15_R1/0016; no commit/push. See PLATFORM_16_SECURITY.md, DATA_RETENTION.md, LEGAL_DRAFTS.md. Legal documents provisional, not published.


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
