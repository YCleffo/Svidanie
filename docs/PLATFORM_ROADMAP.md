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
