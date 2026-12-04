# Architecture

## Current system

```text
Browser (Next.js)
  ├─ Supabase Auth session (cookie/JWT)
  ├─ Supabase publishable key for workspace membership reads
  └─ FastAPI requests with the user's bearer access token
       ├─ Supabase Auth: validate caller
       ├─ Supabase REST: read tenant-scoped import metadata
       ├─ Supabase Storage: read the private CSV object
       └─ Pandas: calculate metrics and answer supported questions
```

### Frontend

- Next.js 14 App Router with TypeScript.
- Supabase SSR cookie sessions and middleware claim validation.
- Dashboard, CSV upload, saved-import reload, record search/filter/drilldown, Business Analyst, and executive PDF download.
- The browser never receives a service-role key.

### API

- FastAPI exposes health, demo analytics, CSV analysis/import, saved import, records, analyst, and executive report endpoints.
- Caller bearer tokens are verified against Supabase Auth.
- Persistent imports require an organization owner/admin.
- Saved-data endpoints query metadata using the caller's JWT. Supabase RLS limits visible rows.
- Pandas performs deterministic calculations. The first Business Analyst release uses supported question patterns rather than a hosted LLM.

### Supabase

- Dedicated project: `BizPilot-AI`.
- Public tables: organizations, organization_members, customers, subscriptions, invoices, usage_events, and data_imports.
- Every public application table has RLS enabled.
- Tenant policies use private helper functions to verify organization membership and admin roles.
- CSV objects are stored in the private `bizpilot-imports` bucket. Storage policies derive the organization from the first path segment and check membership/role.
- The public `create_workspace` RPC is SECURITY INVOKER. Its narrowly scoped helper lives in the non-exposed `private` schema, checks `auth.uid()`, and uses an empty search path.

## Trust boundaries

1. The browser and uploaded CSV content are untrusted.
2. The publishable key is safe for browser use only because RLS is enabled and policies are restrictive.
3. The API forwards the caller's bearer token. It does not use a service-role key for tenant reads or writes.
4. Supabase RLS is the authoritative row-level tenant boundary; API organization IDs are selectors, not proof of access.
5. Private Storage policies independently protect the underlying CSV objects.
6. Core metrics do not depend on an LLM. Unsupported questions are declined rather than guessed.

## Upload lifecycle

1. Validate file extension, size, CSV parse, row count, and column limit.
2. For persistence, require a valid Supabase session and owner/admin membership.
3. Upload the raw CSV to the private bucket under `{organization_id}/{import_id}.csv`.
4. Insert metadata and calculated metrics into `public.data_imports`.
5. If metadata insertion fails, attempt to delete the just-uploaded object.
6. On later requests, fetch only the latest import visible through RLS, then retrieve its private object using the same caller token.

## Operational limitations

- The first release analyzes the latest saved CSV per workspace; it is not a normalized warehouse or a full multi-source ETL pipeline.
- Temporary CSV analysis without an organization ID is non-persistent.
- Rate limiting and abuse controls should be added before opening anonymous analysis to high-volume public traffic.
- Multi-workspace switching and role-based UI affordances remain future improvements.
- Forecasting and causal inference are intentionally not presented as established capabilities.
