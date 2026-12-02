# Architecture

## First milestone

- Web: Next.js dashboard that reads analytics from the API and uploads CSV files.
- API: FastAPI validates CSV uploads and calculates deterministic descriptive metrics with Pandas.
- Data platform: Supabase stores tenant-scoped organizations, customers, subscriptions, invoices, and usage events.

The demo endpoint uses illustrative data. Uploaded CSV analysis is in-memory and is not persisted.

## Trust boundaries

1. The browser is untrusted. Never expose a Supabase service-role key there.
2. Supabase Row Level Security is the tenant boundary. Tenant-owned rows include organization_id.
3. The current API has demo and CSV-analysis endpoints only. Authentication and persisted imports are later milestones.
4. AI is not used to calculate financial metrics.
5. Any external or destructive automation must require explicit approval and an audit record.

## Planned evolution

Add Supabase Auth and organization context; persist import jobs and normalized records; add schema mapping for Stripe, HubSpot, and product analytics exports; add Kaggle experiments for forecasting, churn, and anomaly detection; then add an optional evidence-grounded copilot.
