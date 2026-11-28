# Svidanie вЂ” foundation

Independent project. No product models, users, payments or business routes yet.

## Local Docker

Copy .env.example to .env and set a strong database password.
Run `docker compose up -d --build --wait`, then open http://127.0.0.1:8077.
API docs: /api/docs. Health: /healthz and /api/health. Readiness: /api/ready (checks PostgreSQL).
Only Nginx is exposed, on loopback. Bot is disabled by default and makes no Telegram requests.
Use `docker compose exec backend alembic current` to inspect migration state; no revisions yet.
Production TLS, backups, deployment secrets and actual payment integrations are deferred.

## Development

Node 24 LTS recommended. Python 3.13 recommended (Docker supplies both).
Frontend: `cd apps/frontend; npm ci; npm run dev`.
Backend development dependencies: `python -m pip install -r apps/backend/requirements-dev.txt`.
From repository root set PYTHONPATH=apps/backend, run `python -m pytest apps/backend/tests`, `ruff check apps/backend/app apps/backend/tests apps/bot`, `pyright`.
Frontend checks: npm run lint, npm run typecheck, npm test, npm run build.
E2E: npm run test:e2e (after Docker stack starts).

No remote repository is configured. Do not commit .env or captured competitor assets.
