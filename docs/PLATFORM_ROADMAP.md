# Svidanie — recovered roadmap

Stages 01–12 are implemented to varying levels; historical details live in PLATFORM_02–12. The following is a proposed continuation, not a recovered verbatim customer agreement.

| Stage | Scope | Status |
|---|---|---|
| 12_R1 | Payment acceptance, quality, isolated integration, backup/upgrade evidence, context recovery | Local pass; external/release checks partial |
| 13 | Constructor and recipient UX, richer configurable scenarios, access and attachments | Source and local quality pass; integration pending |
| 14 | Original themes, animations, mobile UX, visual polish | 14_A/B source and local quality pass; browser/DB acceptance pending |
| 15 | Admin workflow, aggregate metrics and operations | Proposed |
| 16 | Security, legal/privacy, support/refund and retention | Proposed |
| 17 | Production TLS, secrets, monitoring, storage/DB backup and restore | Proposed |
| 18 | Release acceptance and live external integrations | Proposed |

Gate: no new functionality until 12_R1 is accepted or remaining risks explicitly documented. No real payments without merchant configuration, verified fiscalization and approval. Scope, brand, tariff, design and deadlines require business agreement.

## Current accepted checkpoint — 14_R1
Stages 13 and 14 now locally integrated into main 8077 (0014). PLATFORM_14_R1_LOCAL_PASS, 91/91 automated tests plus smoke checks. Next PLATFORM_15 admin/analytics; release gates 16–19 remain proposed. See PLATFORM_14_R1_ACCEPTANCE.md.

## PLATFORM_15 checkpoint
Admin analytics and management source implemented; PLATFORM_15_PARTIAL pending authenticated E2E and refund/accounting follow-up. Main remains 14_R1 pending acceptance.

## PLATFORM_15_R1 checkpoint
Local finance/admin acceptance PASS: 111/111 automated tests and smoke checks; primary 8077 at 0016. Outbound real refunds and provider/fiscal acceptance remain commercial integration gates. Next PLATFORM_16 security, privacy and retention. See PLATFORM_15_R1.md.

## PLATFORM_16 checkpoint
Security/privacy implementation PARTIAL; local functional acceptance passed: 52 backend + 19 frontend + 43 authenticated E2E tests, identity/media/expiry and retention smoke. Account deletion and CSRF verified on isolated volumes. Main deployment unchanged. Remaining: race/load stress, remote CI, production security and legal/retention gates; close PLATFORM_16_R1 before PLATFORM_17.

## PLATFORM_16_R1 checkpoint

LOCAL_PASS / RELEASE_GATES_OPEN: authenticated Playwright 43/43, backend 52/52, frontend 19/19, 36 concurrency scenarios and invitation/media quotas pass on isolated 8081; four privacy smoke scripts wired into CI. Next PLATFORM_17. Remote CI, representative load, production security and legal gates remain open. Main 8077 unchanged. See PLATFORM_16_SECURITY.md.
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
