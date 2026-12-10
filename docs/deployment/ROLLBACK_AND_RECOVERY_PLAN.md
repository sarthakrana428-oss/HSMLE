# Rollback & Recovery Plan — HSMLE India B2B Portal

## Previous Working State
- **Git Commit:** `3415c5a` on `main`
- **Database Backup:** `backend/data/hsmle.db.backup_before_cat3_cleanup`

## Rollback Procedures
1. **Frontend (Firebase Hosting):**
   - Open Firebase Console -> Hosting -> Release History -> click **Rollback** on the previous stable release.
2. **Backend (Render):**
   - Open Render Dashboard -> `hsmle-backend` -> **Events / Deploys** -> click **Rollback to this deploy** on the last healthy commit, or revert the Git commit on `main`.
3. **Database Recovery:**
   - Restore `backend/data/hsmle.db` from `backend/data/hsmle.db.backup_before_cat3_cleanup` (or the latest Render Persistent Disk snapshot) and restart the backend service.
