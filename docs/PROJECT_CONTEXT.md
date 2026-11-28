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
