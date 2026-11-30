# PLATFORM_19_R8_R8 - release preflight

VERDICT: PARTIAL / ADMIN_E2E_BLOCKED / PRIMARY_UNCHANGED.

Current candidate 8079: acceptance-r7 frontend, occasion-r4 backend, schema 0021; primary 8077 schema 0018, payments disabled. Both readiness endpoints HTTP 200. Existing R7 evidence: 61 E2E passed, 9 skipped, populated restore and isolated upgrade PASS.

R8: local pytest 95/95; fixed RUF001 false positives in intentional Russian strings via Unicode escapes (runtime strings unchanged), formatted 0021_new_year.py and scripts/ops/backup.py. Ruff lint PASS, format PASS 108 files including changed ops scripts. Candidate alembic check PASS. Added ignore pattern for isolated Playwright output directories. Local pyright not installed in .venv; not reverified in this phase.

Admin test variables still absent. Prior bootstrap tool block remains; no workaround attempted. Operator must configure a dedicated test account and run authenticated acceptance with the isolated stack. Deployment and Docker cleanup deferred until that gate passes. No partner monetary conditions set, no live payments, no commit/push.
