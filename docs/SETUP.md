# Setup

## Supabase

BizPilot AI uses its own Supabase project. Do not reuse credentials from DocuMind-RAG or another project.

Set these variables in the Render `bizpilot-web` service (root directory `apps/web`):

```env
NEXT_PUBLIC_SUPABASE_URL=https://qvetldiesupaesyaeofb.supabase.co
NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY=<BizPilot-AI publishable key>
NEXT_PUBLIC_API_URL=https://bizpilot-api-mjyi.onrender.com
```

Use the publishable key only in the browser. Never add a Supabase secret/service-role key to a `NEXT_PUBLIC_*` variable or commit any secret to GitHub.

The database migrations are in `supabase/migrations/`. They have already been applied to the dedicated BizPilot-AI project. For a fresh environment, apply them in timestamp order.

## Authentication

The Next.js app uses Supabase Auth with cookie-based sessions through `@supabase/ssr`. The middleware validates JWT claims and protects the dashboard. Configure the Supabase Auth URL settings after deployment:

- Site URL: your deployed BizPilot frontend URL
- Redirect URL: `https://YOUR-FRONTEND-DOMAIN/auth/callback`
- For local development: `http://localhost:3000/auth/callback`

Email confirmation may be enabled. If enabled, users must confirm their email before signing in.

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

Set `NEXT_PUBLIC_API_URL=http://localhost:8000` and the two Supabase public variables in `apps/web/.env.local`, then run:

```bash
npm run dev
```

Production frontend: https://bizpilot-web-mjyi.onrender.com\n\nOpen http://localhost:3000.

## Tests

```bash
pip install -e ".[dev]"
pytest
```
