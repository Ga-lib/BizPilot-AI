# BizPilot AI

An evidence-first business intelligence workspace for company and SaaS operations.

**Live app:** https://bizpilot-web-mjyi.onrender.com  
**API health:** https://bizpilot-api-mjyi.onrender.com/health  
**Repository:** https://github.com/Ga-lib/BizPilot-AI

## What it does

BizPilot AI lets an authenticated workspace import a CSV and inspect its business data through a dashboard.

- Revenue, account-status, employee, industry, and regional summaries.
- CSV import with a 10 MB and 100-column limit.
- Persistent imports, private to each workspace.
- Search, industry/region/status filters, and company-level drilldowns.
- Evidence-first Business Analyst answers with source filename, source columns, row count, and calculation notes.
- Executive PDF report generation.
- Dataset-relative business signals, clearly distinguished from live predictions.

Core metrics are calculated deterministically with Pandas. The first Business Analyst release maps supported questions to calculations; it is not a general-purpose LLM and does not invent unsupported forecasts or causal claims.

## Architecture

| Layer | Technology |
|---|---|
| Frontend | Next.js 16, React, TypeScript, Tailwind CSS, Recharts |
| API | Python 3.11+, FastAPI, Pandas, NumPy |
| Auth and data | Email and password accounts, Postgres (Neon) |
| Hosting | Render |
| CI | GitHub Actions |

See [architecture](docs/ARCHITECTURE.md), [setup](docs/SETUP.md), and [testing](docs/TESTING.md).

## Repository layout

- `apps/web` — authenticated Next.js dashboard.
- `apps/api` — FastAPI endpoints and deterministic analytics.
- `apps/api/app/db` — database schema and connection handling.
- `docs` — architecture, setup, security, testing, and product roadmap.
- `ml/notebooks` — reserved for reproducible ML experiments.

## Security model

- The browser never talks to the database. Only the API holds the connection string.
- Passwords are hashed with scrypt. Session tokens are random, expire after 30 days, can be revoked, and are stored only as SHA-256 digests.
- Every saved-data query joins on workspace membership, so another workspace's data answers 404.
- Repeated failed logins are limited per email.
- Persistent CSV imports require an owner/admin role.
- Never commit database passwords, production exports, or other secrets.

The current release is an MVP, not a certified production security product. Review [security hardening and known limitations](docs/security-hardening.md) before using sensitive business data.

## Run locally

Follow [docs/SETUP.md](docs/SETUP.md) for environment variables and commands. Run API tests with:

```bash
pip install -e ".[dev]"
pytest
```

The web build and API tests run through GitHub Actions on relevant changes.

## License

MIT, see [LICENSE](LICENSE).
