# PLATFORM_17 — operations and production readiness

## Status
PLATFORM_17_LOCAL_PASS / RELEASE_GATES_OPEN. Production-style isolated stack tested on Cucumber (localhost:8443, locally trusted self-signed certificate). Primary 8077 unchanged; no deployment to public infrastructure, commit or push.

## Production configuration
- Use Compose 2.24.4+ (supports !override; tested v5.7.1).
- Use a dedicated external environment file, based on infrastructure/production.env.example. Set a canonical public HTTPS origin, unique project, externally managed certificate and secret directories. Never commit actual credentials or certificates.
- PostgreSQL password, Telegram token and payment secret use mounted files. On Linux restrict the host secret directory to administrators; files must be readable by the respective container users. Check actual ownership/permissions on the target host; Compose file-based secrets are mounts, not an encrypted vault. Empty optional files are acceptable only with their integrations disabled.
- POSTGRES_PASSWORD=unused-file-secret is an interpolation placeholder only, removed from actual production container environment. Generate a strong separate postgres_password file (>=24 chars). Do not change existing database passwords by simply editing the file.
- Certificate files fullchain.pem and privkey.pem are mounted read-only. Use a publicly trusted certificate and independently automated renewal, with nginx configuration validation and reload after renewal.
- Only 443 is published; port 80 is internal health traffic, not an HTTP redirect. Terminate TLS directly at this Nginx; upstream proxy/client-IP rules require additional validation if topology changes. HSTS initially one day; increase only after successful rollout. Backend/bot/frontend root filesystems read-only, temporary storage mounted, capabilities dropped, no-new-privileges. PostgreSQL and Nginx need separate hardening review.
- Keep payment and bot integrations disabled until PLATFORM_18 acceptance. Production preflight rejects unsafe origin, insecure cookies, weak DB secret and synthetic payment settings before migrations.
- Deploy only after operator approval, verified backup, and rollback/maintenance window. Example commands (replace /srv/loventra/production.env with actual external file):
  docker compose --env-file /srv/loventra/production.env -p loventra -f compose.yml -f compose.production.yml config --quiet
  docker compose --env-file /srv/loventra/production.env -p loventra -f compose.yml -f compose.production.yml up -d --build --wait
- Never print fully resolved compose config in shared logs. Protect host Docker access. Pin reviewed image digests and scan OS packages before release.

## Backup and recovery
1. Schedule a maintenance window and prevent all writers including external processes. Stop backend and bot explicitly; keep PostgreSQL running. No automatic downtime in backup.py.
2. Run: python scripts/ops/backup.py create --project loventra --env-file /srv/loventra/production.env --override compose.production.yml --destination /srv/loventra-backups
3. Verify: python scripts/ops/backup.py verify /path/to/complete-backup
4. Start backend and bot and confirm readiness.
5. Recovery drill: python scripts/ops/restore_drill.py /path/to/complete-backup --backend-image svidanie-python:local
   Creates only new isolated DB/container and media volume; validates archive paths, media hashes and database size references; cleans up its own temporary resources. This is not an in-place production restore command.
6. For actual disaster recovery, restore into a fresh deployment with matching image versions and verify content before switching traffic. Never overwrite primary volumes during a drill. Reconcile deletion requests since backup before exposing restored personal data.
7. Backups contain personal information. Protect them using restricted storage, encryption at rest, encrypted off-site replication, independently tested retention and access control. Local backup script creates plaintext archives and SHA-256 integrity checks (not authentication). Off-site transport, encryption and scheduling are still operator release gates. Proposed daily backups / RPO 24h; RTO to be agreed and measured.

## Monitoring
python scripts/ops/monitor.py https://YOUR-DOMAIN --backup-dir /srv/loventra-backups --project loventra
Exit 0 only when frontend/backend health, database readiness, TLS certificate lifetime and optional backup age meet configured limits. Defaults: 14 days certificate remaining, 26 hours backup age. Schedule externally (e.g. systemd timer or monitoring agent) and configure alert delivery; none is installed on the current computer. Freshness check does not replace checksum verification or restore drill. Avoid URL/token/personal data in logs.

## Local evidence
- 66/66 Python tests, including 14 new production preflight cases; Ruff pass, strict Pyright zero diagnostics.
- Production overlay built and all five containers started on separate volumes and port 8443; locally trusted TLS certificate, readiness HTTP 200, HSTS and private no-store observed; production settings/secret loading and read-only root verified; payment disabled.
- Backup correctly refuses active writers. With only isolated backend/bot stopped, DB custom dump and actual normalized media archive created, manifest hashes verified. Restore to fresh resources returned schema 0016_finance_ledger, 1 creator, 1 invitation, 1 media file/reference, no orphan files. No payment/finance rows in this TLS fixture. Isolated services restarted.
- Monitor passed all three endpoints, certificate and backup freshness. New backup/recovery/monitor CI step precedes quota smoke (which deliberately creates synthetic metadata without a file). GitHub runner execution remains unverified.
- Existing PLATFORM_16_R1 E2E 43/43 is historical; not a new PLATFORM_17 browser run.

## Open release gates
Public DNS/CA and renewal, Linux file permission verification, external alerting and backup schedule/encryption/off-site copy, actual recovery RTO and financial restore verification, representative load, OS/container CVE review and image pinning, remote CI, real Telegram/WebView, provider and fiscal integration, legal approval. Proceed with PLATFORM_18 only under these tracked gates.
