#!/usr/bin/env bash
# Execute Playwright in the pinned CI browser runtime, not in the application image.
set -euo pipefail

: "${CI_PLAYWRIGHT_IMAGE:?Missing pinned Playwright image}"
: "${GITHUB_WORKSPACE:?Missing CI workspace}"
: "${RUNNER_TEMP:?Missing CI temporary directory}"
[[ "${IDENTITY_TEST_PROJECT:-}" == svidanie-ci ]]
[[ "${E2E_BASE_URL:-}" == http://127.0.0.1:18077 ]]
[[ "${PAYMENT_MODE:-}" == mock ]]
[[ "${TELEGRAM_BOT_TOKEN:-}" == synthetic-test-token ]]

reports="$RUNNER_TEMP/e2e-reports"
mkdir -p "$reports"

exec docker run --rm --network host --ipc host --init \
  --user "$(id -u):$(id -g)" -e HOME=/tmp -e CI=true \
  -e E2E_BASE_URL -e IDENTITY_TEST_PROJECT -e PAYMENT_MODE -e TELEGRAM_BOT_TOKEN \
  -e E2E_ADMIN_LOGIN -e E2E_ADMIN_PASSWORD \
  -e E2E_GEOAPIFY_MOCK -e E2E_SITE_ORIGIN -e E2E_INDEX_PUBLIC \
  -e PLAYWRIGHT_JSON_OUTPUT_NAME \
  --mount "type=bind,source=$GITHUB_WORKSPACE/apps/frontend,target=/workspace" \
  --mount "type=bind,source=$reports,target=/reports" \
  --mount "type=bind,source=$(command -v node),target=/opt/ci-node,readonly" \
  --workdir /workspace \
  "$CI_PLAYWRIGHT_IMAGE" /opt/ci-node node_modules/@playwright/test/cli.js test "$@"
