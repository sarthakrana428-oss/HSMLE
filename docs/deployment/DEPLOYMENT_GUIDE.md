# Deployment Guide — HSMLE India B2B Portal

## 1. GitHub Preparation
Ensure approved changes (`frontend/js/api.js`, `frontend/admin/js/admin-api.js`, `docs/deployment/`) are committed and pushed to `origin/main`.

## 2. Backend Deployment (Render)
1. Open the Render Dashboard -> **New +** -> **Blueprint** (or **Web Service**) connected to `sarthakrana428-oss/HSMLE` on branch `main`.
2. Render reads `render.yaml`:
   - **Service Name:** `hsmle-backend`
   - **Build Command:** `pip install -r requirements.txt`
   - **Start Command:** `cd backend && uvicorn app.main:app --host 0.0.0.0 --port $PORT`
   - **Health Check Path:** `/health`
3. Set the required secret environment variables in Render Dashboard (`ADMIN_USERNAME`, `ADMIN_PASSWORD`, `GOOGLE_APPS_SCRIPT_URL`, `GOOGLE_APPS_SCRIPT_SECRET`).
4. Verify `GET https://hsmle-backend.onrender.com/health` returns `{"status": "healthy"}`.

## 3. Frontend Deployment (Firebase Hosting)
1. Authenticate Firebase CLI:
   ```powershell
   firebase login --reauth
   ```
2. Deploy hosting from `d:\Projects\FINAL_WEBSITE\HSMLE`:
   ```powershell
   firebase deploy --only hosting
   ```
3. Verify `https://hsmle-india-website.web.app` loads and fetches live data from `https://hsmle-backend.onrender.com/api/categories` and `/api/products`.
