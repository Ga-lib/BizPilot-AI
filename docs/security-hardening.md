# BizPilot AI security hardening

## Scope

This checklist applies only to the dedicated BizPilot-AI Supabase project
(`qvetldiesupaesyaeofb`) and the `Ga-lib/BizPilot-AI` repository.
It does not authorize changes to other projects or services.

## Verified database isolation

A read-only PostgreSQL role simulation was run for each of the two existing
organization owners. Each test ran inside a transaction and was rolled back.

For both accounts, the authenticated role could see:
- Exactly one organization and one membership.
- Exactly one import record.
- Exactly one object in the private `bizpilot-imports` bucket.
- Zero rows or objects belonging to the other organization.

This verifies the current RLS policies against the existing two-tenant fixture.
It is not a substitute for a full end-to-end test using independent browser
sessions and real access tokens.

## API authorization

The FastAPI API verifies the Supabase user from the bearer token. Persistent
CSV uploads additionally require the user to have the `owner` or `admin`
role in the requested organization. Saved imports, company records, drilldowns,
and PDF reports require a bearer token and rely on Supabase RLS for tenant
scoping.

Automated regression tests cover:
- Authentication required for saved-data endpoints.
- Authentication required for persistent CSV uploads.
- Owner/admin roles accepted for imports.
- Member/analyst/viewer roles rejected for imports.
- Membership lookup errors fail closed.

## Remaining manual Supabase Auth setting

The Supabase Security Advisor reports that leaked-password protection is
disabled. Enable it in the BizPilot-AI project only:

Authentication -> Settings -> Password Security -> Leaked password protection.

This setting is not exposed by the connected Supabase management actions used
for this review, so it has not been changed automatically. Recheck the
Security Advisor after enabling it.

## Release gate

Run the API test workflow and web checks before merging. Do not deploy a
security change directly to production without reviewing the pull request and
the CI results.
