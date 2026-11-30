# PLATFORM_19_R8_R3 - magnetic easing refinement

Production build PASS; ESLint PASS; typecheck PASS; Vitest 21/21; Playwright magnetic 4/4 on local production preview http://127.0.0.1:8081 with candidate backend 8079. Dev server failed to hydrate because its module request returned 500 Request Blocked; production build unaffected.

Replaced first-order smoothing with analytic critically damped spring and velocity continuity. First animation frame starts at current position; stable layout hit area retained for translated controls. No scale or rotation; grouped mascot motion, reduced motion, pause and touch covered. Added frame-level hover/exit regression test.

Docker stacks unchanged. R8_R2 authenticated acceptance remains blocked until test credentials are configured. No live payment changes.

## Docker candidate follow-up
Built svidanie-ci-frontend:magnetic-r3 successfully. Compose preflight verified exact candidate container ID and project; recreated only frontend, reloaded candidate nginx, preserved old image as svidanie-ci-frontend:before-magnetic-r3. Primary frontend container ID unchanged; both 8077 and 8079 healthz HTTP 200. Playwright magnetic on 8079: 4/4 passed (10s). Dev preview 8080 still failed to hydrate on retest; no production impact. Authenticated E2E credentials remain absent; no primary deployment or Docker prune.
