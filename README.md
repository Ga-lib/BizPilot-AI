# BizPilot AI

An evidence-first business intelligence workspace for company and SaaS operations.

**Live app:** https://bizpilot-web-mjyi.onrender.com  
**API health:** https://bizpilot-api-mjyi.onrender.com/health  
**Repository:** https://github.com/Ga-lib/BizPilot-AI

## What it does

BizPilot AI lets an authenticated workspace import a CSV and inspect its business data through a dashboard.

- Revenue, account-status, employee, industry, and regional summaries.
- CSV import with a 10 MB and 100-column limit.
- Persistent imports in a private Supabase Storage bucket.
- Search, industry/region/status filters, and company-level drilldowns.
- Evidence-first Business Analyst answers with source filename, source columns, row count, and calculation notes.
- Executive PDF report generation.
- Dataset-relative business signals, clearly distinguished from live predictions.

Core metrics are calculated deterministically with Pandas. The first Business Analyst release maps supported questions to calculations; it is not a general-purpose LLM and does not invent unsupported forecasts or causal claims.

## Architecture

| Layer | Technology |
|---|---|
| Frontend | Next.js 14, React, TypeScript, Tailwind CSS, Recharts |
| API | Python 3.11+, FastAPI, Pandas, NumPy |
| Auth and data | Supabase Auth, Postgres, Storage, Row Level Security |
| Hosting | Render |
| CI | GitHub Actions |

See [architecture](docs/ARCHITECTURE.md), [setup](docs/SETUP.md), and [testing](docs/TESTING.md).

## Repository layout

- `apps/web` — authenticated Next.js dashboard.
- `apps/api` — FastAPI endpoints and deterministic analytics.
- `supabase/migrations` — tenant schema, RLS policies, Storage policies, and indexes.
- `docs` — architecture, setup, security, testing, and product roadmap.
- `ml/notebooks` — reserved for reproducible ML experiments.

## Security model

- Browser code uses only the Supabase publishable key.
- API endpoints verify Supabase bearer tokens before accessing saved workspace data.
- Workspace membership and role checks are enforced by Supabase RLS.
- Raw CSV files live in a private bucket with organization-scoped Storage policies.
- Persistent CSV imports require an owner/admin role.
- Anonymous access to application tables is revoked; RLS remains the tenant boundary.
- Never commit service-role keys, database passwords, production exports, or other secrets.

The current release is an MVP, not a certified production security product. Review [security hardening and known limitations](docs/security-hardening.md) before using sensitive business data.

## Run locally

Follow [docs/SETUP.md](docs/SETUP.md) for environment variables and commands. Run API tests with:

```bash
pip install -e ".[dev]"
pytest
```

The web build and API tests run through GitHub Actions on relevant changes.

## License

No open-source license has been selected yet. All rights reserved unless a license is added.
