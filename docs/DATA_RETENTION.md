# Loventra — data lifecycle and retention

Internal design, not final legal policy. Current implementation and proposed decisions are distinct.

| Data | Current behavior | Proposed before commercial launch |
| --- | --- | --- |
| Admin session | 12h validity; cleanup every 10 min in 16 | retain only current sessions |
| Creator session | 7d validity; cleanup every 10 min in 16 | retain only current sessions |
| Telegram challenge | 5 min; periodic expiry cleanup | same |
| Telegram replay digest | 6 min; periodic expiry cleanup | same |
| Unattached media | 24h TTL, periodic cleanup | same; storage deletion evidence |
| Attached media | kept while referenced | remove after invitation retention window or deletion |
| Drafts | owner deletion; no time-based purge | propose 90 days inactive, review warning/renewal |
| Published links | 30 days access from payment | unchanged |
| Expired/revoked invitations and responses | retained until owner deletion | propose 30 days additional recovery window, then purge personal content; validate legal/operational needs |
| Account profile | until explicit deletion | new 16 self-service deletion, blocked on unsettled payment |
| Financial orders and journal | durable, append-only journal | approve statutory retention with accountant/legal reviewer; keep minimal identifiers |
| Logs | reduced fields; no bearer paths in normal proxy access log | bounded sanitized logging, access controls, retention period |
| Backups | operator-managed copies | encrypted, documented rotation/expiry; ensure deleted personal data isn't restored into active service |

Do not enable automatic destructive retention until owner approves periods, isolated migration/restore tests pass, and legal review is complete. Account deletion is not automatic refund and does not waive consumer rights. Recipients need a support contact to request privacy actions; no account required for recipient. Data held by Telegram/payment provider governed by their actual roles and agreements; map before release.
