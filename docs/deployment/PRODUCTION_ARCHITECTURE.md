# Production Architecture — HSMLE India B2B Portal

## Overview
- **Frontend:** Static HTML/CSS/JS application in `frontend/` hosted on **Firebase Hosting** (`https://hsmle-india-website.web.app`, custom domain target `https://www.hsmleindia.in`).
- **Backend:** Python 3.11.9 **FastAPI** application (`backend/app/main.py`) served by **Uvicorn** on **Render** (`https://hsmle-backend.onrender.com`).
- **Database:** SQLite (`backend/data/hsmle.db`) accessed via SQLAlchemy (`backend/app/database.py`).
- **Static Assets & Catalogues:** Served from FastAPI `/static` and `/catalogues` endpoints, plus frontend `/assets`.
- **Notifications:** Google Apps Script Web App webhook configured via `GOOGLE_APPS_SCRIPT_URL` and `GOOGLE_APPS_SCRIPT_SECRET`.

## CORS Allowed Origins (`backend/app/main.py`)
- `https://hsmle-india-website.web.app`
- `https://hsmle-india-website.firebaseapp.com`
- `https://www.hsmleindia.in`
- `https://hsmleindia.in`
- Local development origins (`localhost:5173`, `127.0.0.1:5173`, `localhost:3000`, `localhost:8000`)
