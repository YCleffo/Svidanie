# PLATFORM_06 — Dynamic Branding

PostgreSQL singleton platform_branding, migration 0002_branding. Neutral seed, no final product name.
Public read API /api/branding; admin GET/PUT /api/admin/branding requires session and PUT Origin check.
Optimistic revision prevents stale writes. Last editor and timestamp stored, no full audit history yet.
Nuxt SSR reads settings using a fixed internal backend origin, no secrets exposed. Refresh after saving.
Admin editor /admin/branding; name, logo/favicon HTTPS URLs, accent, SEO title/description, email, media flag.
External image URLs are loaded by visitors' browsers; managed uploads and storage will replace this option later.
Media flag controls the demo UI, not a server upload policy. No payment or bot secrets in branding.
Telegram architecture: anonymous recipients, optional creator login; official Telegram OIDC for browser,
signed initData validation for Mini Apps, same backend identity/session. Bot approval challenge optional;
must be single-use, short-lived and bound to original browser. Admin password login stays separate.
No live Telegram login yet: bot credentials, HTTPS and registered redirect/origin configuration required.
