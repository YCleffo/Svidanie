# PLATFORM_05 — Administrative authentication

Only administrative accounts are implemented. Public visitors do not need registration.
No default administrator is created. Create one interactively:

    docker compose exec backend python -m app.auth.bootstrap <login>

Use a unique password of at least 12 characters. The CLI refuses existing logins.
Passwords use salted scrypt (N=32768,r=8,p=3). Sessions are random 256-bit opaque
tokens; only SHA-256 token digests are stored in PostgreSQL. Fixed 12-hour expiry,
revocation on logout, rotation on login. Cookies are HttpOnly and SameSite Strict.
Origin allowlist is mandatory for login/logout; production must use HTTPS and
AUTH_COOKIE_SECURE=true. Local Compose explicitly uses HTTP loopback and false.
Account-specific failed-attempt lockout: 5 attempts, 15 minutes; proxy login rate
limit is an additional safeguard. No open registration or default credentials.
Role is admin only; future permissions, recovery, MFA and audit log are deferred.
The frontend admin shell is not itself an authorization boundary; protected APIs
must depend on the server-side current_account check.

Migration 0001_auth introduces accounts/auth_sessions. Compose runs Alembic before
backend starts. Back up production data before migrations; do not downgrade a live DB.
