# Svidanie

Independent invitation and greeting platform. Repository name is technical only; the final brand and commercial scope are not agreed.

Implemented: original Nuxt/Vue UI and constructor, administrator sessions and audit, dynamic branding, versioned template catalog, Telegram creator identity, private media library, persistent invitation drafts, recipient links and responses, and payment-gated publication.

## Local Docker

Copy .env.example to .env and set a strong database password.
Run `docker compose up -d --build --wait`, then open http://127.0.0.1:8077.
API docs: /api/docs. Health: /healthz and /api/health. Readiness: /api/ready (checks PostgreSQL).
Only Nginx is exposed, on loopback. Bot and payments are disabled by default.
Use `docker compose exec backend alembic current` to inspect migration state.

## Administration

Open http://127.0.0.1:8077/admin. No default credentials are provided.
Create the first administrator interactively:
`docker compose exec backend python -m app.auth.bootstrap admin`.
Manage branding, accounts, categories/templates, media, invitations, tariff and payment records; inspect audit history.
Creators sign in through configured Telegram identity; recipients use bearer invitation links without registration.

## Payments and external integrations

Payment modes: disabled (default), mock (isolated synthetic tests only), yookassa_test and yookassa_live.
Never enable live payments without merchant credentials, public HTTPS, fiscalization and refund/support procedures, and explicit approval. See docs/PLATFORM_12.md. No actual Telegram or payment delivery is implied by local tests.
Preserve databases before migration; do not run mutation tests against the primary or a pre-existing demo stack.

## Development

Supported runtimes: Node 24 LTS and Python 3.13. Docker provides both.
For Python editing in VS Code, use Reopen in Container with Dev Containers.
Do not use Python 3.15 preview as the interpreter for this project.
The dev container includes the runtime packages, Ruff and Pyright.
Frontend: cd apps/frontend; npm ci; npm run dev.
Native Python development: install Python 3.13, create a virtual environment and install apps/backend/requirements-dev.txt; install pyright@1.1.414 using Node 24.
Run Python checks from repository root.

## Quality and CI

GitHub Actions runs Python lint/format/typecheck/tests/dependency audit and frontend lint/typecheck/tests/audit/build, followed by an isolated Compose integration job with synthetic Telegram and mock payments.
For local checks use the backend quality Docker target and the frontend package scripts; see .github/workflows/ci.yml. Set the isolated project, synthetic identity, mock guard and test origin exactly as in CI before running mutating E2E.
Remote CI execution is separate from local acceptance; runner billing must permit jobs to start.
The scoped npm override of archiver's readdir-glob addresses GHSA-g3hv-75wg-m249. Remove only after a fixed upstream dependency is available and audit passes.

## Project documentation

- docs/PROJECT_CONTEXT.md — recovered architecture and history
- docs/PLATFORM_ROADMAP.md — proposed continuation
- docs/FEATURE_MATRIX.md — implementation versus verification
- docs/PLATFORM_02.md through docs/PLATFORM_12.md — historical decisions
- docs/PLATFORM_12_ACCEPTANCE.md — current acceptance evidence

Do not commit .env, generated outputs, wheel binaries, database backups, credentials or captured competitor assets.


## Production operations
See docs/PLATFORM_17_OPERATIONS.md and infrastructure/production.env.example. The opt-in compose.production.yml overlay is not used by default. Backup, isolated recovery and monitoring commands are under scripts/ops. Public rollout and external integrations remain gated.

Final local release candidate evidence: docs/PLATFORM_19_RELEASE.md. Commercial release gates remain open.
