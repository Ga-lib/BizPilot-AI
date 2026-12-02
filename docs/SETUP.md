# Setup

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

Requires Node.js 20+.

```bash
cd apps/web
npm install
```

Set NEXT_PUBLIC_API_URL=http://localhost:8000 in apps/web/.env.local, then run npm run dev.
Open http://localhost:3000.

## Supabase

1. Create a Supabase project.
2. Open SQL Editor.
3. Run supabase/migrations/202612030001_initial_schema.sql once.
4. Keep the service-role key private. It is not needed by this initial dashboard.

## Tests

```bash
pip install -e ".[dev]"
pytest
```
