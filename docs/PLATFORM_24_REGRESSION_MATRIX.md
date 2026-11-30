# PLATFORM_24 — Regression Matrix

| Area | Verification | Status | Notes |
|---|---|---|---|
| Sticky preview & breakpoints | `constructor.vue` (`min-width: 760px`), `dropdown-stability.spec.ts`, `preview-mode.spec.ts` | PASS | 390px & 1280px verified |
| Preview tabs & map resize | `LocationMap.client.vue` (`ResizeObserver`), `preview-mode.spec.ts` | PASS | State preserved across tabs |
| Required meeting fields | `meeting-required.spec.ts`, `test_invitation_scenario.py` | PASS | Date, time, place required on accept |
| Color themes & envelope | `recipient-theme.spec.ts`, `occasion-palette.spec.ts`, `envelope-layers.spec.ts` | PASS | All 6 themes + envelope layers |
| Decorative media & hero | `decorative-media.spec.ts`, `hero-stability.spec.ts`, `landing.spec.ts` | PASS | 320px–1440px verified |
| Magnetic & FAQ motion (3x) | `faq-motion.spec.ts`, `magnetic.spec.ts` (`--repeat-each=3`) | PASS | 21/21 passed without `waitForTimeout` |
| Backend Telegram/Payments/Access | `pytest` (113 tests) | PASS | 113/113 passed |
| Controlled defect injection (GATE 18) | `test_identity.py`, `test_invitation_scenario.py`, `test_payments.py` | PASS | All 3 injected defects caught and restored |
