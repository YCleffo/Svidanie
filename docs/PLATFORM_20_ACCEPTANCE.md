# PLATFORM_20 - release acceptance

VERDICT: PARTIAL / PYRIGHT_PASS / PRIMARY_REHEARSAL_PASS / ADMIN_E2E_BLOCKED.

Pyright 1.1.414 (CI-pinned npm package, project .venv interpreter): 0 errors, 0 warnings, 0 informations, exit 0. Previous current candidate evidence: 95 backend tests, 21 unit tests, 61 E2E passed, 9 skipped, no failures.

Fresh primary backup verified: C:/Users/Yuran/Documents/Loventra-recovery/PLATFORM_20-primary/svidanie-20261130T124329060795Z. Primary backend/bot restarted and nginx reloaded; HTTP 200. Isolated restore confirmed 12 fingerprints, zero orphan media, schema 0018_community; isolated upgrade to 0021_new_year passed, preserving all 12 table projections; Alembic check clean. Primary schema not migrated.

E2E_ADMIN_LOGIN and E2E_ADMIN_PASSWORD remain unset. Earlier tool restriction on bootstrap remains; no bypass attempted. Operator must create a dedicated test administrator using documented app.auth.bootstrap on svidanie-ci-backend-1 only, then run the entire Playwright suite with the test credentials and isolated mock configuration. No credentials belong in Git or chat.

Deployment, Docker cleanup and commit remain pending acceptance. No partner terms or live payments changed.

## Owner-requested Docker cleanup
Removed only svidanie-ci: 5 containers, 2 named volumes, 1 network. Verified fresh backup and full restore before deletion: C:/Users/Yuran/Documents/Loventra-recovery/PLATFORM_20-cleanup/svidanie-ci-20261130T130006491201Z; schema 0021, 12 table fingerprints, 44 media references/files, zero orphans. All non-test container IDs preserved. Removed 18 obsolete or duplicate Svidanie image tags; kept current primary tags svidanie-frontend:latest and svidanie-python:local plus svidanie-frontend:release-candidate and svidanie-python:release-candidate. Candidate 8079 now intentionally offline. Primary stays on original images/schema 0018; HTTP 200. Admin E2E remain open; reconstruct isolated test stack for further acceptance. No global prune or other project cleanup.

## Local-only update requested by owner
8077 updated to schema 0021_new_year with existing main PostgreSQL volume, four occasions, latest frontend including price relocation, reduced magnetic motion, scroll and recipient capsule, background tabs and themed native selects. Pre-update verified backup and isolated upgrade: C:/Users/Yuran/Documents/Loventra-recovery/PLATFORM_20-local-update/svidanie-20261130T131811928644Z; 12 table projections preserved. 13 preview E2E and 8 local smoke E2E passed. Payments disabled. Admin acceptance remains incomplete; no commercial launch. Old images retained under rollback-platform20 tags. No test Docker stack retained.
