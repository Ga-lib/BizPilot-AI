# Testing BizPilot AI

## Automated API tests

From the repository root:

```bash
pip install -e ".[dev]"
pytest
```

The suite covers deterministic analytics, evidence-first Business Analyst calculations, upload limits, authentication, workspace role authorization, and organization-scoped saved-import lookups.

## Frontend production build

```bash
cd apps/web
npm install
npm run build
```

GitHub Actions runs the API test suite and frontend production build on relevant pushes and pull requests.

## Manual tenant-isolation acceptance test

Use two separate test accounts, each with a different organization. Do not use customer production exports.

1. Sign in as Account A and create/import a small CSV with a unique marker such as `TENANT_A_ONLY`.
2. Sign out completely. Sign in as Account B in a separate private browser session.
3. Confirm Account B cannot see Account A's organization, import metadata, CSV object, company records, analyst answers, or report.
4. Attempt requests using Account B's valid access token while supplying Account A's organization UUID. All saved-data endpoints must return no data or an authorization error.
5. Repeat in the opposite direction.
6. Confirm an owner/admin can import, while member, analyst, and viewer roles cannot.
7. Confirm direct Storage object reads are denied across organizations.
8. Sign out and confirm saved-data API requests without a bearer token return HTTP 401.

## Upload validation

- Valid CSV under 10 MB and 100 columns.
- File with a non-CSV extension.
- Malformed CSV and empty CSV.
- CSV over 10 MB.
- CSV over 100 columns.
- Missing values, invalid numeric revenue, and duplicate company names.
- Reload after sign-out/sign-in to verify persistence.

## Report validation

Download the executive PDF and confirm it opens. Check the source filename, generation timestamp, KPIs, category breakdowns, methodology, missing-cell count, and dataset-relative caveats.

## Evidence and limitations

A green CI run proves the automated checks passed for that commit; it does not prove production tenant isolation. The manual two-account test is still required before using sensitive business data.
