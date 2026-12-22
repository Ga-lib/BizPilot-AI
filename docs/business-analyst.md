# Evidence-first Business Analyst

The first Business Analyst release answers a focused set of natural-language questions
using calculations over the latest CSV saved in the authenticated workspace.

## Design

- Uses the existing FastAPI service and pandas; no paid LLM or external AI API is required.
- Reads the latest import through the caller's Supabase access token.
- Supabase Row Level Security continues to scope the import and private CSV to the user's organization.
- Returns the answer, source filename, row count, source columns, and calculation description.
- Returns an explicit unsupported response when the question cannot be answered safely.
- Does not invent forecasts, causes, market facts, or values absent from the dataset.

## First-release question types

- Total and average revenue, including average revenue per distinct company.
- Highest/lowest company revenue and top-N company ranking.
- Revenue grouped by industry or region.
- Active, pending, inactive, and full account-status counts.
- Total or average employee count.
- Distinct company count.
- Dataset-relative stale-account counts using a recognized last-order date.
- A basic dataset overview.

## API

`POST /api/v1/analytics/ask`

Requires a Supabase bearer token and a JSON body containing:
- `organization_id`
- `question` (3–500 characters)

The endpoint reads only the latest saved import for that organization. It does not
accept raw SQL, execute user-provided code, or call external model providers.

## Known limitations

This is a deterministic question-to-calculation engine, not a general-purpose
conversational LLM. Questions outside the supported patterns are declined rather
than guessed. Forecasting and causal analysis require additional historical data
and validated methods before they should be exposed.


## Revenue trends and anomaly detection

The analyst can calculate monthly revenue trends from transaction/reporting-period
columns such as `month`, `period`, `transaction_date`, `invoice_date`,
`order_date`, `sale_date`, or `payment_date`, paired with a transaction
revenue/amount column. It aggregates transaction rows into calendar months.

Anomaly checks require at least six distinct months. They use a robust
median-absolute-deviation threshold (modified z-score above 3.5), with an
interquartile-range fallback when the median absolute deviation is zero.
An outlier is a review signal, not proof of fraud or an error.

The engine deliberately excludes `last_order_date` and similar recency fields.
It also excludes annual-revenue and deal-value snapshots from monthly history.
At least three months are required for a trend. Missing periods are not filled,
and no forecasts are generated.
