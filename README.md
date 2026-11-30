# NafsiCare

Prototype decision support for clinical psychologists. **Synthetic data only.** See `AGENTS.md`.

## Run locally

Backend (Python 3.11+), in one terminal:

```powershell
cd backend
python -m venv venv
.\venv\Scripts\python -m pip install -r requirements-dev.txt
.\venv\Scripts\python -m app.manage create-user
.\venv\Scripts\python -m uvicorn app.main:app --reload --no-proxy-headers
```

Frontend, in a second terminal:

```powershell
cd frontend
npm ci
npm run dev
```

Open http://localhost:5173. There is no public sign-up.

Settings come from `backend/.env`. Keep `ENVIRONMENT=development` on your own machine;
any other value sends the session cookie over HTTPS only.
