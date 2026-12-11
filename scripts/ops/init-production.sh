#!/usr/bin/env bash
# Root on the VPS. Existing credentials and production.env are never overwritten.
set -euo pipefail
umask 077
[[ $EUID == 0 ]]
root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.." && pwd)
install -d -o root -g root -m 0700 /srv/lovrenta /srv/lovrenta/secrets \
    /srv/backups/lovrenta /var/lib/lovrenta-deploy
exec 9>/srv/lovrenta/.init-lock
flock -x 9

[[ -f /srv/lovrenta/production.env ]] ||
    install -o root -g root -m 0600 "$root/infrastructure/production.env.example" /srv/lovrenta/production.env
[[ ! -L /srv/lovrenta/production.env ]]
chown root:root /srv/lovrenta/production.env
chmod 0600 /srv/lovrenta/production.env
cd /srv/lovrenta/secrets

create_secret() {
    local name=$1 tmp
    shift
    [[ ! -L $name ]]
    if [[ ! -e $name ]]; then
        tmp=$(mktemp "$name.XXXXXX")
        if ! "$@" > "$tmp"; then
            rm -- "$tmp"
            return 1
        fi
        mv -T -- "$tmp" "$name"
    fi
    [[ -f $name ]]
    # Compose bind-mounts file secrets as-is. The app group is 10001 in the image.
    # PostgreSQL's official entrypoint reads its *_FILE setting as root.
    chown root:10001 "$name"
    chmod 0440 "$name"
}
fernet_key() { openssl rand -base64 32 | tr '+/' '-_'; }
create_secret postgres_password openssl rand -hex 32
create_secret payment_credentials_key fernet_key
create_secret telegram_bot_token true
create_secret yookassa_secret_key true
[[ -s postgres_password && -s payment_credentials_key ]]
