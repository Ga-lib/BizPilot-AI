# Setup

## Environment

| Service | Variable | Value |
|---|---|---|
| `bizpilot-api` | `DATABASE_URL` | Postgres connection string (secret) |
| `bizpilot-api` | `REDIS_URL` | Redis connection string (secret) |
| `bizpilot-api` | `CORS_ORIGINS` | `https://bizpilot-web-mjyi.onrender.com` |
| `bizpilot-web` | `NEXT_PUBLIC_API_URL` | `https://bizpilot-api-mjyi.onrender.com` |

The API creates its tables by itself the first time it uses the database. Never commit the connection strings or put them in a `NEXT_PUBLIC_*` variable.

## API

Requires Python 3.11+.

```bash
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\\Scripts\\activate
pip install -r apps/api/requirements.txt
uvicorn app.main:app --app-dir apps/api --reload
```

Open http://localhost:8000/docs and check http://localhost:8000/health.

## Web

Requires Node.js 22+.

```bash
cd apps/web
npm install
```

Set `NEXT_PUBLIC_API_URL=http://localhost:8000` in `apps/web/.env.local`, then run:

```bash
npm run dev
```

Production frontend: https://bizpilot-web-mjyi.onrender.com

Locally, open http://localhost:3000.

## Tests

```bash
pip install -e ".[dev]"
pytest
```

The account and workspace tests need a disposable Postgres database. They empty its tables, so never point them at a real one:

```bash
TEST_DATABASE_URL=postgresql://postgres:postgres@localhost:5432/bizpilot pytest
```

## Persistent CSV imports

CSV uploads are limited to 10 MB and 100 columns. The API checks the session and the owner/admin role before saving a file. The dashboard loads the latest saved import after sign-in.
