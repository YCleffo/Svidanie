# PLATFORM_19_R6 — occasion designs and demos

Verdict: LOCAL_PUBLIC_UI_PASS. R4–R6 candidate on 8079; primary 8077 healthy and unchanged. Frontend-only changes, no new database migration or dependency. No commit/push.

Independent occasion designs: rose winter meeting, lilac/peach birthday cupcake, green spring bouquet. Occasion-specific copy, FAQs and three/four explanatory steps, reversed desktop composition for spring, original SVG characters, distinct birthday/spring opening and final recipient screens. Existing audience selection, template catalog, R5 custom fields, magnetic translation, pause and reduced motion preserved. No copied competitor assets. No additional flying sleigh to avoid unnecessary motion. Increased CTA spacing on desktop after screenshot review.

Three silent local H.264 MP4 screen montages from actual synthetic recipient previews (meeting 15 seconds, birthday 9 seconds, spring 9 seconds), WebP posters, explicit controls, no autoplay, preload none. Global pause stops playback. Files total 194106 bytes including posters. Reproducible script apps/frontend/scripts/record-occasion-demos.mjs uses local Playwright and FFmpeg. Not cinematic footage or live recording. Assets embedded in final frontend image.

Evidence: ESLint and Nuxt typecheck pass; Vitest 19/19; public Playwright 30/30 including actual browser playback, pause, mobile/desktop, local media response, previous R5 flow and magnetic interactions. Final spacing-only build and focused regression 12/12. Desktop/mobile screenshots reviewed. Both 8077 and 8079 readiness confirmed. No full authenticated browser suite, remote CI or production rollout in this phase. Existing R4/R5 release gates remain open.
