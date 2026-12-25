# Architecture

## Current system

```text
Browser (Next.js)
  └─ FastAPI requests with the user's session token
       ├─ Postgres: accounts, sessions, workspaces, saved CSV files
       ├─ Redis: rate limit for anonymous CSV analysis
       └─ Pandas: calculate metrics and answer supported questions
```

### Frontend

- Next.js 16 App Router with TypeScript.
- The session token lives in a first-party cookie. Middleware only chooses between the login page and the dashboard; the API checks the session on every request.
- Dashboard, CSV upload, saved-import reload, record search/filter/drilldown, Business Analyst, and executive PDF download.
- The browser never receives database credentials.

### API

- FastAPI exposes health, demo analytics, CSV analysis/import, saved import, records, analyst, and executive report endpoints.
- Session tokens are looked up by their SHA-256 digest and must not be expired.
- Persistent imports require an organization owner/admin.
- Saved-data queries join on the caller's workspace membership.
- Pandas performs deterministic calculations. The first Business Analyst release uses supported question patterns rather than a hosted LLM.

### Database

- Any Postgres works. The live app uses Neon, whose free database sleeps when idle and wakes on the next query.
- Tables: users, sessions, organizations, organization_members, data_imports, rate_limits.
- `apps/api/app/db/schema.sql` is idempotent and is applied by the API on its first database use.
- CSV files are stored gzip-compressed. The latest three per workspace are kept.

## Trust boundaries

1. The browser and uploaded CSV content are untrusted.
2. Only the API can reach the database.
3. Organization IDs in requests are selectors, not proof of access. Membership is checked in the same query that reads the data.
4. Core metrics do not depend on an LLM. Unsupported questions are declined rather than guessed.

## Upload lifecycle

1. Validate file extension, size, CSV parse, row count, and column limit.
2. For persistence, require a valid session and owner/admin membership.
3. Save the compressed file and its details in one transaction, and drop imports beyond the latest three.
4. On later requests, read the latest import through the caller's membership.

## Operational limitations

- The first release analyzes the latest saved CSV per workspace; it is not a normalized warehouse or a full multi-source ETL pipeline.
- Temporary CSV analysis without an organization ID is non-persistent.
- Email addresses are not verified and there is no password reset, because the app sends no email.
- Multi-workspace switching and role-based UI affordances remain future improvements.
- Forecasting and causal inference are intentionally not presented as established capabilities.
