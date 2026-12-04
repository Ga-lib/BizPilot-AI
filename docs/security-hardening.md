# BizPilot AI security hardening

## Scope

This audit and the accompanying migration apply only to the dedicated BizPilot-AI Supabase project (`qvetldiesupaesyaeofb`) and `Ga-lib/BizPilot-AI`. No other Supabase project, Render service, or repository is in scope.

## Verified controls

- RLS is enabled on all seven public application tables.
- Organization-owned data policies check membership through private helper functions.
- Admin-only write policies use owner/admin role checks.
- Private CSV Storage policies independently check organization membership or admin role based on the organization UUID in the object path.
- The API validates bearer tokens with Supabase Auth.
- Persistent CSV imports require owner/admin membership.
- Saved imports, records, drilldowns, analyst answers, and PDF reports use the caller's JWT for Supabase reads.
- The workspace creation RPC exposed in `public` is SECURITY INVOKER; privileged creation is isolated in the non-exposed `private` schema with an explicit authenticated-user check and empty search path.
- Private helper functions are SECURITY DEFINER, live outside exposed schemas, use an empty search path, and are executable by authenticated users only.

## Least-privilege migration

The security review found that the `anon` role had broad table grants on public application tables, even though RLS policies did not allow anonymous rows. The migration `20261204050146_least_privilege_grants_and_fk_indexes.sql` revokes those anonymous table privileges and removes TRUNCATE, REFERENCES, and TRIGGER privileges from authenticated users. Existing row-level CRUD privileges remain subject to RLS.

The same migration adds indexes for six foreign keys reported by the Supabase performance advisor. This avoids avoidable scans when related rows are joined or deleted.

## Automated checks

API tests cover:
- Authentication required for saved-data endpoints and persistent uploads.
- Rejection of missing or malformed bearer tokens.
- The 10 MB upload limit.
- Anonymous, non-persistent CSV analysis is limited to five requests per client IP per 60-second rolling window and returns HTTP 429 with `Retry-After` when exceeded. Persistent imports are not subject to this anonymous limit.
- Owner/admin acceptance and member/analyst/viewer rejection.
- Fail-closed behavior when membership lookup fails.
- Tenant organization ID filtering on saved-import metadata queries.

GitHub Actions runs API tests and a Next.js production build on relevant changes. See [TESTING.md](TESTING.md).

## Default privilege hardening

A follow-up migration, `20261205100000_tighten_postgres_public_default_privileges.sql`, revokes default `anon` privileges on public tables, sequences, and functions created by the `postgres` migration role. The live Supabase project confirms these three default ACLs no longer grant `anon` access.

The managed `supabase_admin` role still has a separate default ACL that grants `anon` broad privileges. The available database permissions do not allow changing that role's default ACL. Any migration or tool that creates public objects as `supabase_admin` must explicitly revoke unnecessary `anon` grants from the newly created objects. Verify object grants after every schema change.

## Advisor findings and limitations

- Supabase Security Advisor currently reports leaked-password protection as disabled. The existing project is on the Free plan; this is an account-plan limitation, not something this code migration can safely change. Recheck this setting if the project plan changes.
- The performance advisor reported six unindexed foreign keys; the migration adds the corresponding indexes. It also reports several low-usage indexes. Keep those until representative production query volume exists; do not drop indexes based on a tiny development dataset.
- Default privileges for tables created by the `postgres` migration role are also hardened. The managed `supabase_admin` default ACL still grants `anon` broad table privileges; changing that ACL was rejected by the available database permissions. If a future migration creates public tables as `supabase_admin`, explicitly revoke `anon` and unnecessary table privileges in that migration. Verify grants after every schema change.

## Remaining release gates

- Run CI on the hardening branch and review its result before merging.
- Production database RLS smoke test completed using two distinct existing owner accounts and separate organizations. Under each account's authenticated JWT subject, the opposite organization's row counts were zero for organizations, memberships, imports, and Storage objects; each account saw only its own rows. This used simulated authenticated database claims, not browser-issued access tokens, so the real-session API acceptance test remains open.
- Anonymous CSV analysis uses an atomic Redis sorted-set rolling window (five requests per IP per 60 seconds). All API instances share the same counters, Redis server time avoids worker clock skew, and the key expires automatically. The client IP is SHA-256 hashed before being used in the Redis key. Redis errors and missing configuration fail closed with HTTP 503; there is no per-process fallback. The API uses the socket peer address and ignores caller-supplied forwarding headers, preventing clients from spoofing `CF-Connecting-IP` to evade quotas. If a trusted proxy is introduced later, validate the proxy peer before accepting forwarded client addresses. Production requires a durable Redis-compatible service. Upstash Free currently provides 250 MB, 500,000 commands per month, and durable storage across restarts; this is sufficient as a zero-cost starting point for a low-volume app, but has no paid-tier replication/HA guarantees and enforces monthly command quotas. Render Free Key Value is not suitable because it loses all data on restart. If Upstash's command quota is exceeded or Redis is unavailable, anonymous CSV analysis fails closed with HTTP 503.
- Do not use sensitive customer exports until the above release gates are complete.

This is an application hardening review, not a formal penetration test or compliance certification.
