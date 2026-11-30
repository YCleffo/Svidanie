# PLATFORM_24 — GitHub Actions CI Audit

## Remote CI Investigation (Run #4 on `0f979c7`)

- **Workflow:** `.github/workflows/ci.yml` (`Foundation CI`)
- **Jobs:**
  - `python` (`Python quality`): Failed to start in 2s.
  - `frontend` (`Frontend quality`): Failed to start in 3s.
  - `compose` (`Docker integration`): Skipped (`needs: [python, frontend]`).
- **Root Cause:** GitHub Actions runner billing/spending limit block:
  > *"The job was not started because recent account payments have failed or your spending limit needs to be increased. Please check the 'Billing & plans' section in your settings"*
- **Note:** GitHub API (`https://api.github.com/repos/YCleffo/Svidanie/actions/runs`) returned `404 Not Found` (private repository without `gh` CLI/token); diagnosis was confirmed from the user-supplied GitHub Actions Run #4 screenshot.

## `.github/workflows/ci.yml` Improvements

1. Added `actions/upload-artifact@v4` on `if: failure()` in `compose` job to upload `apps/frontend/test-results` and `apps/frontend/playwright-report` (`retention-days: 7`) alongside `docker compose logs --no-color --tail=200`.
2. Verified all quality gates (`ruff check`, `ruff format --check`, `pyright`, `pytest`, `pip-audit`, `npm audit`, `eslint --max-warnings=0`, `nuxt typecheck`, `vitest`, `nuxt build`, `playwright`, `scripts/ci/*`) fail-fast without `continue-on-error` or `|| true`.
