# SmartMeal Python backend

This folder is the **complete backend**. FastAPI handles every `/api/*` route:
auth, sessions, saved plans, waitlist, account export/deletion, admin CSV,
health/status, and all AI calls. The Next.js app only renders UI and proxies
requests here through `src/app/api/[...path]/route.ts`.

## Run locally

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements-dev.txt
python -m uvicorn app.main:app --env-file ../.env.local --reload --port 8000
```

From the repo root use `--app-dir python --env-file .env.local`. Open
<http://localhost:8000/docs> for the interactive Swagger UI.

Run the backend tests:

```powershell
python -m pytest python/tests -q
```

## Endpoints

All endpoints are defined in `app/routes.py`.

| Endpoint | What it does |
| --- | --- |
| `POST /api/auth/signup`, `login`, `logout` | Account creation, sign-in and session cookies |
| `GET /api/auth/me` | Current user |
| `POST /api/scan` | Vision recognition with demo fallback |
| `POST /api/plan` | AI planning with diet/allergy rules and local-engine fallback |
| `GET/POST /api/plans` | List or save plans |
| `GET/DELETE /api/plans/{id}` | Open or delete one plan |
| `GET /api/account/export` | Download account data |
| `DELETE /api/account/delete` | Password-confirmed account deletion |
| `POST /api/waitlist` | Join the waitlist |
| `GET /api/admin/waitlist` | Bearer-protected CSV export |
| `GET /api/health`, `/api/status` | Health and provider configuration |

JSON errors use `{ "error": "..." }`, rate-limit errors include `Retry-After`,
and writes reject foreign `Origin` headers.

`POST /api/plan` accepts `household.diet` (`omnivore`, `vegetarian`, `vegan`,
`gluten-free`) and `household.allergies` (`dairy`, `eggs`, `gluten`, `nuts`,
`soy`, `fish`, `shellfish`). The constraints are added to the AI prompt and
enforced again on the response; the local fallback uses a filtered recipe
library, so a plan never contains a blocked ingredient.

## Files

| File | Role |
| --- | --- |
| `main.py` | App, error handler, request IDs and security headers |
| `routes.py` | Every API endpoint |
| `ai.py`, `sanitizer.py`, `planner.py`, `demo_data.py` | AI providers, dietary filtering, output validation and local planning |
| `auth.py`, `db.py`, `account_data.py` | Sessions, storage and export payloads |
| `config.py`, `security.py`, `rate_limit.py`, `logging_utils.py`, `utils.py` | Infrastructure |
| `tests/` | 49 pytest tests |

## Deployment

`render.yaml` is a free-tier Render Blueprint for this folder. Set the AI keys,
Supabase credentials and `ADMIN_TOKEN` on the Python host. Then set
`PYTHON_API_URL` on Vercel to that service's public origin; the Next.js proxy
keeps cookies same-origin for the browser, so no frontend code changes are
needed.
