# PLATFORM_14_C — ambient background engine

2026-11-28. Independent implementation in Svidanie. Reference: sibling Svidanie-audit-20261128-143253/capture, public screenshots, HTML/CSS evidence. Meeting shows blue snow-like particles; birthday and March 8 have decorative falling objects and short particle fountains. No competitor code or assets transferred.

## Implementation
- 12 typed modes (including none): snow, hearts, petals, flowers, confetti, balloons, stars, sparkles, bubbles, autumn, fireflies. Separate from card entry motion.
- Deterministic particle positions, negative animation delays, bounded DOM (up to 30 desktop / 18 mobile per layer), CSS transform/opacity, decorative pointer-events none. IntersectionObserver and visibilitychange pause; prefers-reduced-motion and local persisted pause; lifecycle cleanup. Original inline SVG and CSS geometry, no new dependency.
- Page backgrounds on home, constructor and opened recipient page; card and recipient preview use same settings. Event burst on opening, fountain on acceptance/greeting completion and observed publication; no celebration triggered by decline. PIN/schedule screens do not reveal protected appearance.
- Creator effect, density 1–3, speed 1–3, opacity 20–80, six palettes; draft create/edit and public response share typed content. API checks allowed effects and limits against frozen template policy; payment mutation guard unchanged.
- Admin per-template ordered effect allowlist, defaults, upper bounds and live preview. Category-specific defaults seeded by migration; no runtime hardcoded category binding. Existing catalog version JSON normalized, existing invitations keep background none. No legacy records deleted. Migration 0013_ambient_backgrounds is one-way; restore verified backup to roll back.
- PRODUCT_RULES unchanged: 400 RUB initial tariff, 30 days, recipient chooses details, holiday greetings remain.

## Verified
Linux Ruff lint/format (80 files), strict Pyright 0 errors/warnings, Pytest 44/44. ESLint, TypeScript, Vitest 17/17 and production build pass; upstream css.devSourcemap warning remains.
Fresh isolated Docker project svidanie-ambient-visual at http://127.0.0.1:8080, all five services healthy, migrations from empty DB through 0013 passed, Alembic check clean. Payment and Telegram disabled. Initial 6/6 ambient Playwright cases pass at 320/390/430/1280/1920 and holiday switching. Final extended browser results recorded below after completion.

## Boundaries
Main 8077 and pre-existing payment demo 8078 not redeployed; isolated visual demo intentionally kept for review. Actual Safari/iOS, Telegram WebView, device performance and populated migration drill remain pending. End-to-end authenticated creator draft/payment/recipient publication acceptance and remote CI remain open. No real money, external messaging, commit or push.

## Final browser evidence
Sequential isolated Playwright run: 16/16 passed (7 ambient cases, 1 admin policy save/publish/unpublish, 2 constructor, 2 recipient, 4 visual templates). Includes configurable density/palette, persisted pause, greeting fountain cleanup, accepted/declined flow and all five viewports. Initial failures were an exact palette label locator and simultaneous trace-directory collision; corrected locators and ran sequentially with distinct output directory. Final ESLint pass. Primary Alembic still 0008_payments; visual demo 0013_ambient_backgrounds. Verdict PLATFORM_14_C_PARTIAL overall; local visual/admin acceptance PASS. Authenticated creator save/payment/public link roundtrip, real device profiling, populated restore and remote CI pending.
