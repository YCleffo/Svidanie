# PLATFORM_19_R8_R7 - acceptance regression

VERDICT: PARTIAL / CANDIDATE_READY / ADMIN_E2E_BLOCKED.

Fixed obsolete static Loventra logo color assertion and constructor template theme overwrite: category changes apply recipient preference, explicit template selection retains authored default. Initial E2E run also encountered concurrent Playwright artifact-directory conflict; final run used isolated output directory.

ESLint, typecheck, Vitest 21/21, production Docker build PASS. Candidate frontend image svidanie-ci-frontend:acceptance-r7. Full Playwright 70 discovered, 61 passed, 9 admin-dependent skipped, 0 failures, isolated synthetic Telegram identity and mock payments. E2E_ADMIN_LOGIN/PASSWORD absent; no attempt to bypass prior tool block.

Primary historical backup restore and isolated upgrade 0018_community -> 0021_new_year PASS; 12 original table projections preserved. Fresh candidate backup verified: C:/Users/Yuran/Documents/Loventra-recovery/R8_R7-candidate/svidanie-ci-20261130T122144469459Z. Restore PASS 12 table fingerprints, 22 creators, 212 invitations, 49 orders, 62 finance events, 44 media files/references, 0 orphans; schema 0021_new_year. Immediately after restart candidate readiness briefly returned 502; after backend healthy and nginx reload both 8077 and 8079 HTTP 200.

Primary unchanged; no Docker cleanup or live payments; no partner rate or payout terms invented. Admin E2E and remaining commercial gates still open. No commit/push.
