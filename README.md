# BizPilot AI

An AI-assisted business intelligence workspace for SaaS teams.

> **Status:** Foundation / MVP in active development.

BizPilot AI turns operational business data into explainable metrics, forecasts, customer-risk signals, and decision support. The first release prioritizes reliable analytics and transparent calculations. LLM features are optional and never required for core reporting.

## Product principles

- **Evidence first:** every metric and recommendation should be traceable to source records.
- **Tenant isolation:** every customer workspace is isolated by Supabase Row Level Security (RLS).
- **Human approval:** external or destructive actions require explicit approval.
- **Free-tier first:** local development and the core analytics path must not depend on paid AI APIs.
- **No fabricated numbers:** missing data is shown as unavailable, never silently guessed.

## Planned stack

| Layer | Technology |
|---|---|
| Web app | Next.js, TypeScript, Tailwind CSS |
| API | Python, FastAPI, Pydantic |
| Data and auth | Supabase (managed Postgres, Auth, Storage, RLS) |
| Analytics | Pandas, NumPy, scikit-learn, Statsmodels |
| ML experiments | Kaggle Notebooks; optional Hugging Face |
| Charts | Recharts |
| Source control | GitHub |

## Initial modules

1. Revenue intelligence: MRR, ARR, churn, retention, and revenue movement.
2. Customer intelligence: customer health and churn-risk indicators.
3. Product intelligence: usage trends and engagement.
4. Forecasting and anomaly detection.
5. Support-ticket themes and sentiment (later phase).
6. AI Business Copilot with evidence-grounded answers (optional provider).
7. Approval-based recommendations and automation (later phase).

## Repository layout

- `apps/web` — Next.js dashboard.
- `apps/api` — FastAPI application and analytics services.
- `supabase/migrations` — database schema, indexes, and RLS policies.
- `ml/notebooks` — reproducible Kaggle-friendly experiments.
- `docs` — architecture, setup, security, and deployment notes.

## Development status

The repository is being built in milestones. The first milestone establishes the API, dashboard shell, Supabase schema, sample data, and test scaffolding. Deployment credentials are intentionally not committed.

## Security

Never commit API keys, Supabase service-role keys, database passwords, customer exports, or production secrets. Use environment variables in each hosting provider. The browser must only receive the Supabase publishable/anon key; privileged keys stay on the server.

## License

To be decided.
