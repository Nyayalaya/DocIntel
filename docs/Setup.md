# Setup.md — DocIntel™ Local Development Setup (Windows & VS Code)

## 1. Prerequisites
- Git
- Python version selected and pinned by the project
- PostgreSQL
- VS Code (with Python extension) or Antigravity
- Optional Docker Desktop for local dependencies
- Optional Redis/queue only if selected
- Optional Node.js LTS and Angular CLI (only if developing the optional standalone Angular UI)
- Provider credentials stored securely for LLM/OCR/embedding services

Verify in Windows PowerShell or Command Prompt:
```bat
git --version
py --version
```

## 2. Create repository
```bat
mkdir C:\Projects\DocIntel
cd C:\Projects\DocIntel
git init
mkdir app
mkdir tests
```

Open `C:\Projects\DocIntel` in VS Code (`code .`) and select the project `.venv` Python interpreter.

Create virtual environment:
```bat
py -m venv .venv
.venv\Scripts\activate
python -m pip install --upgrade pip
```

## 3. Install initial API/document dependencies
```bat
pip install fastapi uvicorn[standard] pydantic pydantic-settings python-multipart pymupdf pdfplumber opencv-python sqlalchemy alembic
```
Install OCR dependencies according to the selected replaceable OCR provider (e.g., PaddleOCR) and its official CPU/GPU compatibility instructions. Pin versions after testing on the target Windows machine.

For PostgreSQL support, add the selected async/sync driver (e.g., `asyncpg` or `psycopg`). Add `pgvector` integration only when implementing optional RAG.

Freeze the verified environment:
```bat
pip freeze > requirements-lock.txt
```

## 4. Environment variables
Create `.env.example` with placeholders:
```env
APP_ENV=development
APP_NAME=DocIntel
API_V1_PREFIX=/api/v1
DATABASE_URL=postgresql+asyncpg://USER:PASSWORD@localhost:5432/docintel
DOCUMENT_STORAGE_PATH=./storage
MAX_UPLOAD_MB=25
AUTH_ISSUER=replace-me
AUTH_AUDIENCE=docintel-api
LLM_PROVIDER=replace-me
LLM_API_KEY=replace-me
OCR_PROVIDER=replace-me
EMBEDDING_PROVIDER=replace-me
EMBEDDING_API_KEY=replace-me
RAG_ENABLED=false
```
Copy to `.env` and populate securely. Never commit `.env`.

## 5. Run API
Once `app/main.py` exists:
```bat
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```
- Swagger / OpenAPI: `http://127.0.0.1:8000/docs`
- Liveness: `http://127.0.0.1:8000/health/live`

Do not expose the development server to a public network.

## 6. Database
- Create a dedicated PostgreSQL database (`docintel`) and least-privilege account.
- Configure SQLAlchemy and Alembic migrations (`alembic upgrade head`).
- Enable `pgvector` only when optional RAG is enabled.
- Use synthetic or masked data for development.

## 7. Antigravity
1. Open the `DocIntel` repository in VS Code / Antigravity.
2. Keep project documents in the repository root or linked documentation folder.
3. Ask Antigravity to read [`Agents.md`](Agents.md) and all architecture documents.
4. Ask for repository inspection and implementation plan before code generation.
5. Implement one phase/feature at a time.
6. Review diffs, run tests and update documentation.

## 8. Git hygiene
Ignore `.venv/`, `.env`, `__pycache__/`, `.pytest_cache/`, `storage/`, OCR intermediates, logs, local databases, `node_modules/`, and test documents containing sensitive data. Commit `.env.example` only.
