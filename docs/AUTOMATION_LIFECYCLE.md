# Automation lifecycle

Account-owned rules transition draft → pending_deployment → cancelled → draft. No active state or blockchain deployment is implied. Edits and deletion are restricted to drafts. Mutations and audit snapshots share a database transaction; row locking is effective on PostgreSQL, not SQLite. Audit records survive rule deletion but not account deletion. No public audit API or tamper-proof storage is provided yet. Existing CI covers SQLite lifecycle and isolation; PostgreSQL concurrency and live deployment remain pending.
