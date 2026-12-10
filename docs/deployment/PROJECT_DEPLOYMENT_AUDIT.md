# Project Deployment Audit — HSMLE India B2B Portal

- **Audit Date:** 2026-12-10
- **Project Directory:** `d:\Projects\FINAL_WEBSITE\HSMLE`
- **GitHub Repository:** `https://github.com/sarthakrana428-oss/HSMLE.git`
- **Production Branch:** `main`
- **Base Commit Audited:** `3415c5a` (*Add static assets batch 25/25*)

## Infrastructure Summary
- **Frontend Hosting:** Firebase Hosting (`hsmle-india-website`, public directory `frontend/`)
- **Backend Hosting:** Render Web Service (`hsmle-backend`, Python 3.11.9, FastAPI + Uvicorn via `render.yaml`)
- **Database:** SQLite (`backend/data/hsmle.db`, 4.25 MB, 12 tables, 10 categories, 669 products, `PRAGMA integrity_check: ok`)
- **Email Notifications:** Google Apps Script Web App (`EMAIL_PROVIDER=google_apps_script`)

## Findings & Fixes Applied
1. **Frontend API URLs (CRITICAL — FIXED):**
   - `frontend/js/api.js` and `frontend/admin/js/admin-api.js` previously resolved `BASE_URL` to `http://<hostname>:8000` on all non-8000 ports.
   - Updated both files to use `https://hsmle-backend.onrender.com` on production hosts while preserving `http://localhost:8000` / `http://127.0.0.1:8000` for local development.
2. **Backend Render Deployment (PENDING USER ACTION):**
   - `https://hsmle-backend.onrender.com/health` currently returns `404 Not Found` (service needs to be created/deployed in Render Dashboard from `render.yaml`).
3. **Firebase CLI Authentication (PENDING USER ACTION):**
   - Firebase CLI OAuth token expired (`401 Unauthenticated`); requires `firebase login --reauth` before running `firebase deploy --only hosting`.
4. **SQLite Persistence on Render (WARNING):**
   - `render.yaml` does not attach a Persistent Disk; runtime writes (enquiries, quotations, admin edits) will reset on redeploy unless a Render Persistent Disk or managed PostgreSQL database is configured.
