# Roadmap

## Delivered

- [x] Monorepo foundation and Render deployment.
- [x] FastAPI health and deterministic Pandas analytics.
- [x] Next.js authenticated dashboard with cookie sessions.
- [x] Accounts, organizations and organization membership.
- [x] Workspace isolation on every saved-data query.
- [x] Persistent CSV import metadata and raw-file storage.
- [x] Owner/admin authorization for persistent imports.
- [x] Dashboard KPIs, revenue breakdowns, account signals, and company drilldowns.
- [x] Evidence-first Business Analyst without a paid LLM dependency.
- [x] Executive PDF report endpoint.
- [x] API security and analytics tests plus GitHub Actions workflows.
- [x] Login, sign-up and anonymous-analysis rate limits.
- [x] Two-account tenant isolation tests against real Postgres.

## Next

- [ ] Add an explicit workspace switcher for users in multiple organizations.
- [ ] Add email verification and password reset.
- [ ] Add web component and browser-level tests.
- [ ] Define revenue metrics from normalized subscription and invoice records.
- [ ] Add CSV schema mapping and import history management.
- [ ] Add audit events for workspace membership and data import actions.
- [ ] Add forecasting only after historical data quality and evaluation criteria are defined.
- [ ] Consider optional evidence-grounded LLM features behind an explicit provider setting.

## Release principle

Do not claim a capability as production-ready until automated checks and user-facing behavior have both been verified. Keep the core analytics path usable without paid model APIs.
