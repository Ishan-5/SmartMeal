# SmartMeal Python backend

A small **FastAPI** service that mirrors the planner in `src/lib/plan.ts`. It runs
alongside the Next.js app — the TypeScript routes stay unchanged, so the deployed
product keeps working whether or not Python is running.

## Run it locally

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements-dev.txt
uvicorn app.main:app --app-dir python --reload --port 8000
```

From the repo root, `uvicorn app.main:app --app-dir python` works because
`python/app` is the package root. Open <http://localhost:8000/docs> for the
interactive Swagger UI.

Run the Python tests:

```powershell
python -m pytest python/tests -q
```

## Endpoints

| Endpoint | What it does |
| --- | --- |
| `GET /health` | Liveness plus the active provider (`groq` or `local`) |
| `GET /api/status` | Configuration and demo-mode summary |
| `POST /api/plan` | Builds a plan from `{ ingredients, household }` |

`POST /api/plan` calls Groq when `GROQ_API_KEY` is set. If the key is missing,
the request times out or the model returns unusable JSON, it falls back to the
local recipe engine and reports `"mode": "demo"`. Responses are passed through
the same sanitizer rules as the TypeScript API (`app/sanitizer.py`).

## Files

| File | Role |
| --- | --- |
| `app/main.py` | FastAPI routes, Groq call and fallback |
| `app/planner.py` | Recipe ranking, grocery gaps and plan assembly |
| `app/sanitizer.py` | Validation of untrusted model output |
| `app/schemas.py` | Pydantic request models |
| `tests/` | Planner, sanitizer and endpoint tests |

## Use it from Next.js

The optional bridge `POST /api/python/plan` forwards a request to this service
when `PYTHON_API_URL` is set, for example `PYTHON_API_URL=http://localhost:8000`.
Without that variable the bridge returns `503` and the regular `/api/plan` route
continues to serve the app. Only the origin is used, so any path in the URL is
ignored and the service is always called at `/api/plan`.

To deploy the Python side, host this folder on any Python-friendly free tier
and set `PYTHON_API_URL` to its public origin. This repo still ships the
TypeScript planner as the default, so deployment is not blocked on Python.
