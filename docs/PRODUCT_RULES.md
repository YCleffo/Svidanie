# Product rules — confirmed 2026-11-28

The platform retains all occasion categories, including dates, birthdays and March 8. Do not remove greeting scenarios or category/template management. The previous proposal to turn it into a date-only product was explicitly rejected.

For meeting invitations: creator chooses design, recipient name, message and attachments; the selected template determines the scenario. Recipient opens the link, accepts or declines, then freely selects date, time, place, food/drinks and activity. The creator and template administrator must not choose, restrict or reorder those answers. Fields are currently optional; this is a provisional UX decision. Pure greeting templates retain their greeting flow. PIN and optional scheduled opening refer to link access only, not the date of the meeting.

Publication tariff: initial target 400 RUB, editable in admin. A confirmed payment publishes the link for 30 days (720 hours); drafts have no expiry until payment. Repeated payment reconciliation must never extend the deadline. Expired links return HTTP 410 before accessing content, media, unlock, open or reply. Existing orders retain their snapshotted prices. Creator sees expiry; expired links cannot be copied from the interface.

Implementation: strict personalization-only create/update contract (recipient, message, theme); response mode derived on the server from the template snapshot; no arbitrary recipient field order or creator-defined answer options. The fixed choice list lives in the recipient flow, while greeting and invitation modes remain in the catalog. Migration 0011_product_rules removes obsolete JSON keys, adds expires_at and changes the old default tariff 29900 to 40000 kopecks, preserving any other configured price. Existing published/revoked links get expiry from successful order timestamp or created_at if no such order exists. This is a one-way data migration: use a verified pre-upgrade backup for rollback. No DB rows deleted.

Source only; primary Docker remains at 0008 until isolated migration and E2E checks pass. The removed legacy scenario configuration is superseded; legacy single-media storage remains for now. Full canonical attachment refactor, if desired, must migrate existing references rather than delete user data. Read CODEX_HANDOFF.md.

## Presentation settings (14_C)
Background effect is independent of card entrance animation and recipient planning. Admin controls template effect availability and limits; creator personalizes effect, density, speed, opacity and palette. Published invitation freezes selected settings. Local visitor pause is a display preference, not an invitation edit. Initial occasion-specific effects are configurable visual defaults, not new business rules.

## Canonical attachment contract (14_R1)
Supersedes earlier legacy-media notes: all attachments are ordered rows in invitation_attachments, positions 0–4. API uses media_ids and attachments only. Public media requires explicit asset ID. Payment reconciliation alone publishes invitations. Main 8077 at 0014. No change to recipient-owned planning, greeting categories, price or validity.
