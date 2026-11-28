# PLATFORM_02 — Core Architecture & UI Foundation

## Decisions
- Repository/Compose identifiers are technical only; no customer-facing brand is assigned.
- Public branding is a typed presentation contract with neutral fallback. Later replace the temporary state provider with the public settings API backed by PostgreSQL. No database table yet. Secrets must never be returned through public settings.
- UI is original Vue/Nuxt. No competitor bundles, fonts, images, text or tracking identifiers are copied.
- The archived audit contains 18 desktop/mobile states including landing, checkout entry, legal pages and birthday/spring categories. Inline CSS documents category-specific palettes and decorative animations. We use the general patterns of a mobile-first layout, step navigation, theme selection and preview, not their source implementation.
- Demo categories and themes are fixtures only, not product requirements or persistent records. The demo cannot publish, send or charge.
- UI primitives and preview contract are independent of future API persistence. Product screens, actual recipient flow, media and payments remain subject to scope agreement.
- Backend is still a modular-monolith foundation, with no product tables or authentication.
- Local development uses Python 3.13 .venv or the quality container and Node 24. CI must keep strict checks enabled.
