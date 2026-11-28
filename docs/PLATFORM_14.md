# PLATFORM_14 — Visual templates and responsive UX

2026-11-28. Source implementation; no deployment. PRODUCT_RULES.md remains authoritative: birthdays, March 8 and other greetings retained; recipient freely chooses date/time/place/food/activity for invitations. No price/validity changes in this stage.

## 14_A
Responsive editor and preview; desktop sticky preview with internal scroll; smaller mobile gutters; accessible controls; PIN/schedule screens; recipient progress and focus movement; reduced-motion support. Implemented before the final product-rule correction.

## 14_B
Backend/frontend typed palettes expanded to rose, sage, cream, midnight, lavender and peach; motion styles none, fade, unfold, celebrate, bloom. Controlled CSS-only bounded effects, decorative ornaments, motif-dependent shapes, visual template-picker thumbnails and typed admin options. Card remount restarts motion when style changes. New themes and animations are provisional design decisions, not client-approved brand assets.

Migration 0012_visual_templates seeds meeting-evening (date invitation), birthday-confetti (greeting), spring-bloom (greeting), preserving existing template versions, existing category enablement and existing records. Missing categories or conflicting template IDs are not overwritten. Downgrade requires pre-upgrade backup.

## Evidence
Linux quality container: Ruff lint and format (78 files), strict Pyright 0 errors/warnings, Pytest 42/42. Frontend ESLint, Nuxt typecheck, Vitest 15/15, Nuxt production build passed. Existing upstream css.devSourcemap deprecation warning remains. Added visual-templates.spec.ts (320/390/1280 widths, reduced motion, template selection and holiday greeting). New E2E and actual browser visual acceptance not run, as the preceding isolated integration was blocked and deferred by user. Primary stack remains 0008_payments; source head 0012_visual_templates. No database migration or deployment, no commit/push.

Verdict PLATFORM_14_PARTIAL: source and local quality pass, browser visual and isolated DB acceptance pending. Continue independent admin/analytics development in PLATFORM_15; Codex must finish deferred acceptance.

## 14_C — ambient background engine
12 typed modes, independent settings and per-template admin policy, page/card/recipient layers and finite celebration bursts. Source head 0013_ambient_backgrounds. Fresh isolated Docker at port 8080 and 16/16 browser cases passed; backend 44/44 and frontend 17/17. See PLATFORM_14_C_ACCEPTANCE.md for remaining release gates.
