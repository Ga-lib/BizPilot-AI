# BizPilot AI security notes

## Controls

- Passwords are hashed with scrypt and a random salt. Unknown emails and wrong passwords get the same answer.
- Session tokens are 256-bit random values. The database stores only their SHA-256 digests. They expire after 30 days and are deleted on sign-out.
- Failed logins are limited to 10 per email in 15 minutes. New accounts are limited to 200 per day.
- Every saved-data query joins on workspace membership. Another workspace's data answers 404, and importing into it answers 403.
- Persistent CSV imports require the owner or admin role.
- Uploads are limited to 10 MB and 100 columns.
- Anonymous CSV analysis is limited to five requests per client address in 60 seconds. The counter is an atomic Redis script shared by all API instances. Addresses are hashed, and forwarding headers from callers are ignored.
- A missing or unreachable database or Redis fails closed with HTTP 503.

## Automated checks

API tests run in GitHub Actions against real Postgres and Redis services. They cover sign-in, session expiry, login limits, two-account workspace isolation on every saved-data endpoint, roles, upload limits, and outages. See [TESTING.md](TESTING.md).

## Known limits

- Email addresses are not verified and there is no password reset.
- Workspace isolation is enforced by the API's queries. The database has no row-level policies behind them.
- The session cookie is readable by page scripts, because the web app and the API are on different sites.

This is an application review, not a penetration test or compliance certification. Do not upload sensitive customer data.
