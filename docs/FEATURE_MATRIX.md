# Svidanie — feature matrix

| Area | Implementation | Evidence / limitation |
|---|---|---|
| Docker and core API | Implemented | Primary five services running; 0008, readiness 200 |
| UI system and constructor | Implemented | Historical local E2E; current lint, typecheck and unit tests pass |
| Admin sessions, branding, audit | Implemented | Historical local checks; no MFA/recovery |
| Telegram creator identity | Implemented | Synthetic tests; real bot/Mini App not verified |
| Media library | Implemented | Historical media smoke; quotas and TTL; no independent decoder sandbox |
| Catalog/template versions | Implemented | Historical local E2E; controlled renderer |
| Persistent invitations/replies | Implemented | PLATFORM_12 live; PLATFORM_13 source adds PIN/schedule, multiple attachments and custom scenarios; integration pending |
| Payment gate/orders/tariff | Implemented | Primary and demo 0008; 35 backend tests and 16 isolated E2E passed; real payments disabled |
| Mock payment | Implemented | Isolated guard; never enable in production |
| YooKassa test/live SBP | Code implemented | External merchant credentials, HTTPS, actual payments/webhook not verified |
| Fiscalization/refunds | Partial / external | Explicit live gate; no internal fiscal integration or automated refunds |
| CI | Configured | Remote execution not verified |
| Production/security/backup | Partial | Local DB restore/upgrade passed; populated data, media restore and production hardening pending |

Evidence as of recovery 2026-11-28. Historical acceptance is not a fresh rerun.

| Ambient effects and settings | Implemented | 12 modes, admin policy, draft/content persistence wiring, isolated 16/16 browser suite; authenticated creator payment/public-link roundtrip pending |

## 14_R1 consolidation checkpoint
Canonical attachments and paid background roundtrip verified in full 30-case browser suite; PIN/schedule, payment gating, expiry and recipient responses also passed. Main stack 0014; real external integrations and production release unverified. Older rows above describing source-only 0008 refer to historical checkpoints.

## PLATFORM_15 checkpoint
Admin aggregate analytics, daily CSV, creator sessions and paginated lists implemented; local unit/build and anonymous access checks pass; authenticated integration pending. Refund processing, net revenue and settlement reports remain unimplemented.
