# PLATFORM_24 — Test Inventory & Integrity

## Summary Counts

- **Backend pytest (`apps/backend/tests/`):** 23 test files (+ `conftest.py`, `helpers.py`), **113 tests** (113 passed, 0 failed, 0 skipped on host with `ffmpeg` via `imageio-ffmpeg` or `skipif` when `ffmpeg` absent).
- **Frontend Vitest (`apps/frontend/tests/`):** 12 test files, **27 tests** (27 passed, 0 failed, 0 skipped).
- **Playwright E2E (`apps/frontend/e2e/`):** 54 spec files (+ `meeting-time.ts` + new `helpers/auth.ts`, `helpers/dates.ts`).
  - 17 specs are env-gated (`test.skip`) when `PAYMENT_MODE !== 'mock'`, `TELEGRAM_BOT_TOKEN !== 'synthetic-test-token'`, or `E2E_ADMIN_LOGIN` is unset (intended for isolated CI Compose stack, not primary `8077`).
- **CI Smoke Scripts (`scripts/ci/`):** 12 Python scripts (10 smoke scripts + `backup-fixture.py` + `cache-wheel.py`), all referenced in `.github/workflows/ci.yml` or `docs/PLATFORM_09.md`.

## Test Quality Improvements

1. **Backend Test Helpers Unified:** Added `apps/backend/tests/conftest.py` (`asgi_client` fixture) and `apps/backend/tests/helpers.py` (`make_payment_order`, `patch_yookassa_client`, `sign_init_data`), eliminating duplicated `httpx.AsyncClient` / `asyncio.run` / `PaymentOrder` / `MockTransport` / HMAC boilerplate across `test_admin.py`, `test_auth.py`, `test_branding.py`, `test_catalog.py`, `test_finance.py`, `test_health.py`, `test_identity.py`, and `test_payments.py`.
2. **Eliminated `waitForTimeout` in E2E:** Replaced all 5 `waitForTimeout` calls in `apps/frontend/e2e/faq-motion.spec.ts` (4) and `apps/frontend/e2e/magnetic.spec.ts` (1) with deterministic `expect.poll(...)` bounding-box / computed-style stability checks.
3. **Eliminated Hardcoded 2030 Dates in E2E:** Added `apps/frontend/e2e/helpers/dates.ts` (`futureIsoDate`, `futureIsoTimestamp`) and updated `recipient-theme.spec.ts` and `z-analytics.spec.ts`.
4. **Shared E2E Auth Helper:** Added `apps/frontend/e2e/helpers/auth.ts` (`buildInitData`, `loginMiniApp`, `loginAdmin`) and adopted it in `z-analytics.spec.ts`.
5. **No Useful Tests Deleted:** Zero tests were removed or weakened; all assertions remain intact.
