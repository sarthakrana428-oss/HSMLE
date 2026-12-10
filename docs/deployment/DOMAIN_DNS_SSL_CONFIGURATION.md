# Domain, DNS & SSL Configuration — HSMLE India B2B Portal

## Endpoints
- **Firebase Default URL:** `https://hsmle-india-website.web.app` (SSL active, HTTP 200)
- **Firebase Secondary URL:** `https://hsmle-india-website.firebaseapp.com` (SSL active)
- **Backend API URL:** `https://hsmle-backend.onrender.com` (Pending Render deployment; Render auto-provisions TLS/SSL)
- **Custom Domain:** `https://www.hsmleindia.in` / `https://hsmleindia.in`
  - **Current Status (2026-12-10):** `https://www.hsmleindia.in` returns HTTP 200 (114,963 bytes) — currently pointing to a different/older site, not Firebase Hosting.
  - **Action Required (when ready):** In Firebase Console -> Hosting -> Add custom domain (`www.hsmleindia.in` & `hsmleindia.in`), obtain the Firebase TXT verification and A records, and apply them in the DNS provider only after explicit approval. Never modify MX/email records.
