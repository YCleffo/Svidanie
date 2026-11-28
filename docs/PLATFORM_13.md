# PLATFORM_13 — Constructor and recipient experience

2026-11-28. Implemented three slices in the existing Svidanie codebase. Main Docker remains at PLATFORM_12 / 0008_payments pending isolated acceptance. No commit or push.

## A — Access
Optional six-digit PIN and scheduled opening in constructor and saved draft editor. Migration 0009_invitation_access. Existing links default to immediate access without PIN. Server enforces access for content, media, open and reply. PIN stored as salted scrypt hash; no plaintext in response/validation errors. Five failures per invitation trigger 15-minute lockout, plus nginx per-IP rate limit. Successful unlock grants a signed path-scoped HttpOnly SameSite cookie for 24 hours. PIN is supplementary protection, not identity authentication; lockout permits denial of access by a link holder. Server UTC, local-time input/display.

## B — Multiple attachments
Migration 0010_invitation_attachments adds ordered supplemental references with restrictive media FK and cascade on invitation deletion. Legacy media_id stays the first attachment; old rows do not need backfill. New media_ids contract accepts up to five unique assets; legacy single asset supported, simultaneous formats rejected. Owner and availability checks, deterministic row locking, payment mutation guard, and media expiration/deletion protection include supplemental references. Legacy public /media remains; new /media/{asset_id} verifies membership and invitation access. Constructor supports sequential upload, mixed media, preview, HEIC selection for authenticated creators and library ordering. Draft editor supports selecting/reordering library assets. Pending local uploads appear after selected library items; anonymous preview remains one file. Existing quotas remain.

## C — Scenario customization
Optional custom invitation question and acceptance message; up to eight unique predefined choices for place, food and activity, or free text if no choices configured. Date/time retain native inputs. No required response fields; decline and skip remain available. Backend validates configured choices and reply membership. Content stored in existing JSONB; old rows use defaults. Editor, preview, recipient page and draft updates use same contract.

## Acceptance boundaries
Unit/contract tests added for access, attachment query/contract and scenario validation. Access E2E spec exists; additional multi-attachment E2E write and isolated integration command were blocked by the tool security layer. User instructed to continue independent work and leave blocked checks to Codex. No bypass attempted. Do not claim DB migration, live E2E or deployment of 13 has passed. See CODEX_HANDOFF.md for remaining tasks.

## Local quality evidence
Final backend: Linux Ruff lint and format (75 files), strict Pyright 0 errors/warnings, Pytest 41/41. Final PLATFORM_13 frontend: ESLint, Nuxt typecheck, Vitest 13/13 and Nuxt production build passed. Build emits an existing upstream css.devSourcemap deprecation warning. Main DB remains 0008; new migrations and full E2E remain unverified. Verdict PLATFORM_13_PARTIAL (source and local quality pass; integration pending).
