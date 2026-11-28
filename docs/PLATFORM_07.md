# PLATFORM_07 — Admin Panel

- Admin layout with authenticated client gate, responsive navigation and logout.
- Server-authorized overview, account listing/creation/enable/disable, and paginated audit APIs.
- Every mutation requires Origin and an administrator session. Account status changes lock actor and target in UUID order, reject self changes, revoke disabled account sessions. No default credentials.
- Audit records account creation/status changes and branding writes in the same database transaction. No password, session token or branding field values are recorded. Application exposes read-only audit API; DB superusers can modify records. Existing activity is not backfilled.
- Catalog is an explicitly read-only inventory of current demo fixtures. Editing, persisted template definitions and publication are deferred until product scope is agreed.
- Real metrics count admin accounts, active sessions, audit events and branding revision, not invented product analytics.
- No new public user identities, payment logic, MFA, recovery, or Telegram connection.
- Migration 0003_admin_audit is additive.
