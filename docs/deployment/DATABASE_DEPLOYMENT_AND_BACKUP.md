# Database Deployment & Backup — HSMLE India B2B Portal

- **Database Engine:** SQLite (`backend/data/hsmle.db`, 4.25 MB)
- **Integrity Check (2026-12-10):** `PRAGMA integrity_check` -> `ok`
- **Tables Verified (12):** `categories` (10 rows), `subcategories`, `products` (669 rows), `product_specifications`, `product_features`, `enquiries`, `quotation_requests`, `quotation_items`, `admin_users` (2 rows), `admin_audit_logs`, `notification_records`, `sqlite_sequence`.
- **Migrations:** Schema is created/verified via SQLAlchemy `Base.metadata.create_all(bind=engine)` on startup; no pending destructive migrations.
- **Existing Backups:**
  - `backend/data/hsmle.db.backup_before_cat3_cleanup`
  - `backups/backup_email_impl_20261111_203400`
- **Production Persistence Warning:** On Render Web Services without a Persistent Disk, runtime writes to SQLite are ephemeral across redeploys. Attach a Render Persistent Disk mounted at `/opt/render/project/src/backend/data` or migrate `DATABASE_URL` to managed PostgreSQL for durable production writes.
