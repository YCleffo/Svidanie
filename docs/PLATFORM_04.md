# PLATFORM_04 — Constructor UI

- Editor retains appearance, personal message, and preview; scenario settings are added to the last stage.
- Category fixtures default to an invitation for a meeting and a greeting for birthdays or spring. These are not final product categories.
- Typed pure recipient state machine: opening, message, optional response, optional preferences, terminal result.
- Preview has a real decline branch, no coerced responses. Recipient preferences are optional and limited to configured fields.
- Data and media stay in browser memory; no API writes, persistence, publication, payments, or real sending.
- Mobile/desktop test coverage includes previous editor tests and recipient acceptance, decline, reset and greeting.
- Actual publishing, persistence, identity, template management, and commercial scope are deferred.
