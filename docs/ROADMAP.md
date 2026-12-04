# Roadmap

## Delivered

- [x] Monorepo foundation and Render deployment.
- [x] FastAPI health and deterministic Pandas analytics.
- [x] Next.js authenticated dashboard and Supabase SSR session handling.
- [x] Supabase organizations and organization-membership model.
- [x] RLS policies for all public application tables.
- [x] Private Storage bucket and organization-scoped CSV policies.
- [x] Persistent CSV import metadata and raw-file storage.
- [x] Owner/admin authorization for persistent imports.
- [x] Dashboard KPIs, revenue breakdowns, account signals, and company drilldowns.
- [x] Evidence-first Business Analyst without a paid LLM dependency.
- [x] Executive PDF report endpoint.
- [x] API security and analytics tests plus GitHub Actions workflows.
- [x] Least-privilege grant hardening and missing foreign-key indexes.

## Next

- [ ] Add an explicit workspace switcher for users in multiple organizations.
- [ ] Add rate limiting and upload abuse protection.
- [ ] Add real-token, two-account end-to-end tenant isolation tests.
- [ ] Add web component and browser-level tests.
- [ ] Define revenue metrics from normalized subscription and invoice records.
- [ ] Add CSV schema mapping and import history management.
- [ ] Add audit events for workspace membership and data import actions.
- [ ] Add forecasting only after historical data quality and evaluation criteria are defined.
- [ ] Consider optional evidence-grounded LLM features behind an explicit provider setting.

## Release principle

Do not claim a capability as production-ready until automated checks and user-facing behavior have both been verified. Keep the core analytics path usable without paid model APIs.
