# PLATFORM_19_R8_R1 — acceptance follow-up

VERDICT: PARTIAL / POPULATED_RESTORE_PASS / ADMIN_E2E_BLOCKED / DEPLOYMENT_DEFERRED.

## Verified on Cucumber, 2026-11-30

- Original candidate backup verified cryptographically, but restore correctly rejected a missing physical media file: 24 database rows, 23 files. The missing record was an unreferenced 209715199-byte synthetic quota fixture, not evidence of loss of actual uploaded content.
- Fixed scripts/ci/privacy-quota-smoke.py to remove the artificial media row in finally and assert cleanup; removed exactly one pre-existing synthetic row from svidanie-ci only, with explicit ID, creator name, size and no-attachment predicate. Re-ran quota smoke: invitation quota, count quota, byte quota and fixture cleanup all PASS (exit 0).
- Observed Docker Compose returning primary container IDs for explicit project svidanie-ci. Fixed scripts/ops/backup.py to discover exact project/service labels via Docker, validate inspected labels and state, require a single backend and PostgreSQL, and use the selected PostgreSQL ID for dump and fingerprints. Legacy --env-file/--override options are accepted for compatibility but no longer choose live containers. Python compilation passed for both changed scripts.
- Repeated candidate backup and isolated restore: BACKUP_VERIFY_PASS, RESTORE_DB_FINGERPRINT_PASS (12 tables), RESTORE_SCHEMA 0020_support_telegram, RESTORE_DRILL_PASS media_files=43 media_references=43 orphan_files=0. Exit 0. Counts: accounts 2, branding 1, creators 22, invitations 210, media 43, orders 45, tariffs 5, finance events 58, refunds 1, reviews 0, partners 0, referrals 0.
- Successful backup: C:/Users/Yuran/Documents/Loventra-recovery/R8_R1-candidate/svidanie-ci-20261130T092207392214Z. Earlier rejected backup retained as evidence; do not use it for recovery.
- Negative check: attempting backup with candidate writers running correctly refused with exit 1.
- Both stacks restarted/ready as applicable: 8077 and 8079 /api/ready returned HTTP 200. Primary was not migrated or recreated by R8_R1. Candidate remained isolated with mock payments; no live payments enabled.

## Remaining gates

- Documented isolated admin bootstrap plus Playwright command blocked by the tool's safety system before execution. No attempt to bypass. Nine admin-dependent browser tests remain unverified; previous R8 browser result 51 passed, 9 skipped.
- Partner financial commission and payout terms remain owner decisions; no rate or monetary obligation introduced.
- Main 8077 update deferred until admin acceptance passes; retain candidate 8079 and its Docker resources to allow the pending checks. Do not prune unrelated Platform containers, images or volumes.
- No git commit/push or remote CI execution in R8_R1. Existing worktree changes preserved.
