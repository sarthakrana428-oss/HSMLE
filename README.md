# HSMLE India Corporation — B2B Web Portal

Official production repository for the **HSMLE India Corporation Industrial Quality Control & Metrology Instruments B2B Web Portal**.

---

## 🚀 Quick Start (Running the Website)

### One-Click Launch
Run from this directory:
```cmd
python run_servers.py
```
*(or double-click `start-portal.bat`)*

- **Public Portal:** [http://localhost:5173](http://localhost:5173)
- **Admin Inventory Grid:** [http://localhost:5173/admin/products.html](http://localhost:5173/admin/products.html)
- **Catalogue Manager:** [http://localhost:5173/admin/catalogues.html](http://localhost:5173/admin/catalogues.html)
- **FastAPI Backend & API Docs:** [http://localhost:8000/docs](http://localhost:8000/docs)

---

## 📂 Project Architecture
- `frontend/` — Full responsive B2B web application with modern square-card equipment showcase, filtering, and admin suite.
- `backend/` — High-performance FastAPI server with SQLite (`data/hsmle.db`).
- `backend/static/images/products/` — 1400×1400 museum-grade studio machine photography with official subtle HSMLE watermark.
- `backend/static/catalogues/` — Official factory PDF catalogues synchronized with live equipment images.
