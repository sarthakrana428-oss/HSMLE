# Environment Variables Reference — HSMLE India B2B Portal

> **Security Note:** Never store real secrets in Git or documentation. Configure secret values only in the Render Dashboard.

## Backend (Render — `hsmle-backend`)

| Variable | Required | Default / Source | Notes |
|---|---|---|---|
| `PYTHON_VERSION` | Yes | `3.11.9` (`render.yaml`) | Python runtime version |
| `SECRET_KEY` | Yes | Auto-generated (`render.yaml`) | JWT signing secret |
| `ALGORITHM` | Yes | `HS256` (`render.yaml`) | JWT algorithm |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | Yes | `1440` (`render.yaml`) | 24-hour token expiry |
| `ADMIN_USERNAME` | Yes | Set in Render Dashboard | Initial admin username |
| `ADMIN_EMAIL` | Yes | `info@hsmleindia.com` | Admin email |
| `ADMIN_PASSWORD` | Yes | Set in Render Dashboard | Initial admin password |
| `EMAIL_PROVIDER` | Yes | `google_apps_script` | Email delivery provider |
| `GOOGLE_APPS_SCRIPT_URL` | Yes | Set in Render Dashboard | Web App `/exec` URL |
| `GOOGLE_APPS_SCRIPT_SECRET` | Yes | Set in Render Dashboard | 64-char hex secret |
| `EMAIL_FROM` | Yes | `info@hsmleindia.com` | Sender email |
| `EMAIL_FROM_NAME` | Yes | `HSMLE India` | Sender display name |
| `RFQ_NOTIFICATION_EMAIL` | Yes | `sales@hsmleindia.com` | RFQ notification recipient |
| `DATABASE_URL` | Optional | `sqlite:///.../backend/data/hsmle.db` | Override if migrating to PostgreSQL |

## Frontend (Firebase Hosting)
- No build-time `.env` required; `frontend/js/api.js` and `frontend/admin/js/admin-api.js` automatically select `https://hsmle-backend.onrender.com` in production and `http://localhost:8000` locally.
