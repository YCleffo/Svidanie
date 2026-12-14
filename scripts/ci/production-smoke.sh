#!/usr/bin/env bash
# Only for the disposable svidanie-ci project. Uses the same images as CI/release.
set -Eeuo pipefail
trap 'printf "Production smoke failed near line %s\n" "$LINENO" >&2' ERR
cd "$(dirname "${BASH_SOURCE[0]}")/../.."
export MSYS_NO_PATHCONV=1

project=svidanie-ci
edge=svidanie-ci-system-nginx
label="label=com.docker.compose.project=$project"
test -z "$(docker ps -aq --filter "$label")"
test -z "$(docker volume ls -q --filter "$label")"
test -z "$(docker network ls -q --filter "$label")"
if docker container inspect "$edge" >/dev/null 2>&1; then exit 1; fi

export COMPOSE_PROJECT_NAME=$project COMPOSE_DISABLE_ENV_FILE=1
export SVIDANIE_PYTHON_IMAGE="${SMOKE_PYTHON_IMAGE:-svidanie-ci-python:local}"
export SVIDANIE_FRONTEND_IMAGE="${SMOKE_FRONTEND_IMAGE:-svidanie-ci-frontend:latest}"
export SVIDANIE_NGINX_IMAGE="${SMOKE_NGINX_IMAGE:-svidanie-ci-nginx:latest}"
export PUBLIC_ORIGIN=https://lovrenta.example POSTGRES_DB=svidanie_installation_ci
export BOT_ENABLED=false TELEGRAM_AUTH_ENABLED=false PAYMENT_MODE=yookassa_live
export TELEGRAM_PROXY_URL=
# Exercise SEO in the public review phase while keeping the unopened site closed.
export TELEGRAM_STARS_ENABLED=false TELEGRAM_STARS_REFUNDS_ENABLED=false SITE_INDEX_PUBLIC=true
export PHOTON_REVERSE_URL=disabled
production() {
    docker compose -p "$project" --env-file infrastructure/production.env.example \
      -f compose.yml -f compose.production.yml "$@"
}
compose() {
    production -f "$test_port" "$@"
}
native_path() {
    if command -v cygpath >/dev/null; then cygpath -am "$1"; else printf '%s\n' "$1"; fi
}
temp=$(mktemp -d)
test_port=$(native_path "$temp/test-port.yml")
printf '%s\n' 'services:' '  nginx:' '    ports: !override ["127.0.0.1:18077:80"]' > "$temp/test-port.yml"
own_edge=false
cleanup() {
    result=$?
    if (( result != 0 )); then
        if "$own_edge"; then docker logs "$edge" || true; fi
        compose logs --no-color --tail=12 || true
    fi
    if "$own_edge"; then docker rm -f "$edge" > /dev/null; fi
    compose down -v --remove-orphans
    rm -rf -- "$temp"
}
trap cleanup EXIT
mkdir "$temp/secrets" "$temp/tls"
export SECRET_DIR
SECRET_DIR=$(native_path "$temp/secrets")
openssl rand -hex 32 > "$temp/secrets/postgres_password"
touch "$temp/secrets/telegram_bot_token" "$temp/secrets/yookassa_secret_key"
openssl rand -base64 32 | tr '+/' '-_' > "$temp/secrets/payment_credentials_key"
# Git Bash chmod doesn't control the Linux UID of Docker Desktop bind mounts.
if [[ $(uname -s) == Linux ]]; then
    chmod 440 "$temp/secrets"/*
    sudo chown root:10001 "$temp/secrets"/*
fi
openssl req -x509 -newkey rsa:2048 -noenc -days 1 \
    -subj /CN=lovrenta.example -addext subjectAltName=DNS:lovrenta.example,DNS:www.lovrenta.example \
    -keyout "$(native_path "$temp/tls/privkey.pem")" -out "$(native_path "$temp/tls/fullchain.pem")" 2>/dev/null
sed -e 's/lovrenta\.ru/lovrenta.example/g' -e 's/listen 80;/listen 18080;/' \
    -e 's/\]:80;/]:18080;/' -e 's/:443 ssl;/:18443 ssl;/' -e 's/listen 443 ssl;/listen 18443 ssl;/' \
    -e 's/127\.0\.0\.1:8077/127.0.0.1:18077/g' \
    infrastructure/nginx/lovrenta.ru.conf > "$temp/site.conf"
printf 'allow 127.0.0.1;\nallow 127.0.0.2;\nallow 127.0.0.3;\ndeny all;\n' > "$temp/access.conf"
docker create --name "$edge" --network host --label "com.docker.compose.project=$project" \
    nginx:1.28-alpine sh -ec '
        mkdir -p /etc/letsencrypt/live
        mv /tmp/lovrenta-tls /etc/letsencrypt/live/lovrenta.example
        nginx -t
        exec nginx -g "daemon off;"' > /dev/null
own_edge=true
docker cp "$(native_path "$temp/site.conf")" "$edge:/etc/nginx/conf.d/default.conf"
docker cp "$(native_path "$temp/access.conf")" "$edge:/etc/nginx/lovrenta-access.conf"
# The certificates stay in the host-network edge container, never in the app stack.
docker cp "$(native_path "$temp/tls")" "$edge:/tmp/lovrenta-tls"
docker start "$edge" > /dev/null

production config | grep 'published: "8077"' > /dev/null
compose config --quiet
compose up -d --wait --no-build --wait-timeout 180 postgres
legacy_db=svidanie_legacy_ci
compose exec -T postgres createdb -U svidanie "$legacy_db"
legacy_psql() { compose exec -T postgres psql -X -v ON_ERROR_STOP=1 -At -U svidanie -d "$legacy_db" "$@"; }
legacy_migrate() {
    compose run --rm --no-deps -T -e "POSTGRES_DB=$legacy_db" --entrypoint alembic backend "$@"
}
legacy_migrate upgrade 0049_admin_password_reset
legacy_psql <<'SQL'
UPDATE platform_branding SET name = 'Existing brand', contact_email = 'existing@example.invalid',
    support_telegram = 'existing_support', revision = 41 WHERE id = 1;
UPDATE installation_state SET completed_at = '2024-01-01T10:00:00Z',
    payments_approved_at = '2024-01-01T10:00:00Z' WHERE id = 1;
SQL
legal_source='SELECT md5(string_agg(concat_ws(chr(31), id, slug, title, notice, body, effective_on, created_at, published_at), chr(30) ORDER BY id)) FROM legal_revisions'
legacy_fingerprint=$(legacy_psql -c "$legal_source")
legacy_migrate upgrade head
legacy_migrate upgrade head
legacy_migrate check
[[ "$legacy_fingerprint" == "$(legacy_psql -c "$legal_source")" ]]
[[ $(legacy_psql -c "SELECT public_since = completed_at FROM installation_state WHERE id = 1") == t ]]
[[ $(legacy_psql -c "SELECT name, contact_email, support_telegram, revision, executor->>'website' FROM platform_branding WHERE id = 1") == 'Existing brand|existing@example.invalid|existing_support|41|https://lovrenta.ru' ]]
[[ $(legacy_psql -c "SELECT count(*) FROM legal_revisions WHERE published_html IS NOT NULL OR variable_snapshot IS NOT NULL") == 0 ]]
compose exec -T postgres dropdb -U svidanie "$legacy_db"
compose run --rm --no-deps -T --entrypoint sh backend -ec \
    'python -m app.core.preflight && alembic upgrade head && alembic check'
compose up -d --no-build --wait --wait-timeout 180
compose exec -T backend alembic current
compose exec -T backend alembic heads
compose exec -T nginx nginx -t -c /etc/nginx/production.conf
published() {
    docker inspect --format '{{range .NetworkSettings.Ports}}{{range .}}{{println .HostIp .HostPort}}{{end}}{{end}}' \
        "$(compose ps -q "$1")"
}
test "$(published nginx)" = '127.0.0.1 18077'
for service in postgres frontend backend bot; do
    test -z "$(published "$service")"
done

request() {
    docker exec -i "$edge" curl --noproxy '*' --cacert /etc/letsencrypt/live/lovrenta.example/fullchain.pem \
        --connect-to lovrenta.example:443:127.0.0.1:18443 \
        --connect-to www.lovrenta.example:443:127.0.0.1:18443 \
        --connect-to lovrenta.example:80:127.0.0.1:18080 \
        --silent --show-error --max-time 20 "$@"
}
status() { request --output /dev/null --write-out '%{http_code}' "$@"; }
request --fail "$PUBLIC_ORIGIN/healthz" | grep -q '"status":"ok"'
request --fail "$PUBLIC_ORIGIN/api/ready" | grep -q '"database":"connected"'
request --fail --dump-header - --output /dev/null "$PUBLIC_ORIGIN/" | grep -i 'strict-transport-security: max-age=' > /dev/null
for origin in http://lovrenta.example https://www.lovrenta.example; do
    [[ $(request --output /dev/null --write-out '%{http_code} %{redirect_url}' "$origin/path?q=a%2Bb") == \
        '308 https://lovrenta.example/path?q=a%2Bb' ]]
done
request --fail "$PUBLIC_ORIGIN/api/installation" | grep -q '"required":true'
[[ $(request --fail "$PUBLIC_ORIGIN/api/auth/session") == null ]]
[[ $(status "$PUBLIC_ORIGIN/api/payments/config") == 503 ]]
[[ $(status "$PUBLIC_ORIGIN/constructor") == 302 ]]
request --fail "$PUBLIC_ORIGIN/setup" | grep 'Lovrenta' > /dev/null
request --fail "$PUBLIC_ORIGIN/robots.txt" | grep -q '^Disallow: /$'
[[ $(status "$PUBLIC_ORIGIN/sitemap.xml") == 503 ]]
[[ $(status "$PUBLIC_ORIGIN/api/admin/installation") == 401 ]]
[[ $(status "$PUBLIC_ORIGIN/api/admin/payments") == 401 ]]
[[ $(status --interface 127.0.0.4 -H 'X-Forwarded-For: 127.0.0.1' "$PUBLIC_ORIGIN/setup") == 403 ]]

admin_password=$(openssl rand -hex 24)
printf '%s\n' "$admin_password" | compose exec -T backend python -m app.auth.bootstrap edge-ci --password-stdin
login() {
    printf '{"login":"edge-ci","password":"%s"}' "$admin_password" |
        request -H 'Content-Type: application/json' --data-binary @- "$PUBLIC_ORIGIN/api/auth/login" "$@"
}
spoof=(-H 'Forwarded: for=198.51.100.8;proto=http;host=wrong.example' \
       -H 'X-Forwarded-Proto: http' -H 'X-Forwarded-Host: wrong.example')
[[ $(login "${spoof[@]}" -H 'Origin: https://wrong.example' -o /dev/null -w '%{http_code}') == 403 ]]
headers=$(login "${spoof[@]}" -H "Origin: $PUBLIC_ORIGIN" -D - -o /dev/null)
grep -qiE '^set-cookie:.*httponly.*secure' <<< "$headers"
grep -qiE '^set-cookie:.*samesite=' <<< "$headers"
unset admin_password headers

for i in {1..11}; do
    rate=$(status --interface 127.0.0.2 -X POST -H 'Origin: https://wrong.example' \
        -H "X-Forwarded-For: 203.0.113.$i" -H "X-Real-IP: 203.0.113.$i" "$PUBLIC_ORIGIN/api/auth/login")
done
[[ $rate == 429 ]]
[[ $(status --interface 127.0.0.3 -X POST -H 'Origin: https://wrong.example' \
    -H 'X-Forwarded-For: 127.0.0.2' "$PUBLIC_ORIGIN/api/auth/login") == 403 ]]
dd if=/dev/zero bs=1M count=11 2>/dev/null | request --data-binary @- -o /dev/null -w '%{http_code}' \
    "$PUBLIC_ORIGIN/api/media" | grep -qxv 413
[[ $(dd if=/dev/zero bs=1024 count=33 2>/dev/null | request --data-binary @- -o /dev/null -w '%{http_code}' \
    "$PUBLIC_ORIGIN/api/payments/webhook") == 413 ]]

compose stop bot
compose exec -T backend python - < scripts/ci/installation-smoke.py
request --fail "$PUBLIC_ORIGIN/api/installation" | grep -q '"required":false'
[[ $(status "$PUBLIC_ORIGIN/") == 200 ]]
[[ $(request "${spoof[@]}" -o /dev/null -w '%{http_code} %{redirect_url}' "$PUBLIC_ORIGIN/api/ready/") == \
    '307 https://lovrenta.example/api/ready' ]]
compose exec -T frontend node -e '
  const { get } = require("node:http");
  const headers = { host: "lovrenta.example", "x-forwarded-proto": "https", "x-forwarded-for": "203.0.113.1" };
  get("http://nginx/api/ready/", {headers}, r => {
    r.resume();
    if (r.statusCode !== 307 || r.headers.location !== "http://lovrenta.example/api/ready") {
      console.error("Unexpected workload redirect", r.statusCode, r.headers.location);
      process.exitCode = 1;
    }
  })
'
request --output /dev/null "$PUBLIC_ORIGIN/invite/synthetic-private-path?token=synthetic-private-query"
if { docker logs "$edge" 2>&1; compose logs nginx; } | grep 'synthetic-private-'; then exit 1; fi

# Repeat the migration and recreate the app without replacing data volumes.
# The fixture bot never polls the Telegram network after the synthetic setup.
compose stop backend nginx
compose run --rm --no-deps -T --entrypoint sh backend -ec 'alembic upgrade head && alembic check'
compose up -d --no-deps --force-recreate --no-build --wait backend frontend nginx
request --fail "$PUBLIC_ORIGIN/api/installation" | grep -q '"required":false'
request --fail "$PUBLIC_ORIGIN/api/ready" | grep -q '"database":"connected"'

# The failed frontend must fail the health gate. Reusing the checked Compose
# configuration must bring back HTTPS without resetting the migrated database.
cat > "$temp/unhealthy.yml" <<'YAML'
services:
  frontend:
    restart: "no"
    command: ["node", "-e", "process.exit(1)"]
YAML
if compose -f "$(native_path "$temp/unhealthy.yml")" up -d --no-deps --no-build --wait --wait-timeout 20 frontend; then
    echo 'Expected the broken frontend to fail the release health gate'
    exit 1
fi
compose up -d --no-deps --no-build --wait frontend
compose exec -T nginx nginx -s reload -c /etc/nginx/production.conf
request --fail "$PUBLIC_ORIGIN/healthz" | grep -q '"status":"ok"'
request --fail "$PUBLIC_ORIGIN/api/installation" | grep -q '"required":false'
echo PRODUCTION_PROXY_SMOKE_PASS
