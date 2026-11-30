# DocIntel™

**Intelligent Document Processing and Understanding Platform**  
*One Document Intelligence Platform. Any Industry. Any Application.*

## Repository Structure

- `docs/` — Architecture, product, database, API, security, and implementation documentation (see [`docs/INDEX.md`](docs/INDEX.md)).
- `backend/` — Python + FastAPI modular monolith (`docintel` package), SQLAlchemy + Alembic migrations, and pytest suite.
- `frontend/docintel-web/` — Optional standalone Angular 21+ enterprise portal (`docintel-web`).
- `scripts/` — Operational and developer helper scripts.
- `deployment/` — Deployment manifests and environment templates.

## Quick Start (Windows CMD)

### Backend
```bat
cd /d C:\Projects\DocIntel\backend
.venv\Scripts\activate
uvicorn docintel.main:app --reload --host 127.0.0.1 --port 8000
```

### Frontend
```bat
cd /d C:\Projects\DocIntel\frontend\docintel-web
npm start
```
