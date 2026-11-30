# Psychiatry AI Platform

Backend development is underway on `docs/safe-foundation-and-product-scope`. This branch is intentionally separate from `master` so the historical milestones remain untouched.

## Implemented

- FastAPI application with versioned routing (`/api/v1`), liveness and health endpoints.
- A small thread-safe, in-memory LSM-tree-style string key/value engine with sorted runs, tombstones, scans, and compaction.
- A capability endpoint at `GET /api/v1/capabilities` that reports implemented and missing foundations.
- Tests for API health/capability responses and LSM read/write/delete/flush/compaction behavior.

## Important limitations

This is a development foundation, **not a clinical system**. The LSM engine is volatile, single-process, non-durable, and not encrypted. Sign-in exists for accounts, but there is no per-patient authorization, and it must not be used to store patient data, credentials, or other sensitive information. The API does not expose engine write operations. Accounts and sessions are stored in SQLite; see the root README. No diagnosis, treatment, triage, or other clinical decision functionality is implemented. Do not connect real users or sensitive data until privacy, security, access-control, audit, retention, and clinical-safety requirements have been designed and reviewed.

Langflow and Base44 are not connected yet. Their integration needs explicit deployment settings and an authenticated API contract before implementation.

## Local development

Requires Python 3.11+.

```bash
python -m venv .venv
# Windows PowerShell: .venv\Scripts\Activate.ps1
# macOS/Linux: source .venv/bin/activate
python -m pip install -r requirements-dev.txt
cp .env.example .env
uvicorn app.main:app --reload --no-proxy-headers
```

Run tests with `pytest`. Endpoints: `/healthz`, `/api/v1/health`, `/api/v1/capabilities`. Interactive docs are available at `/docs` in development.
