from __future__ import annotations

import re

import pandas as pd

from app.services.analytics import _find_column, _key, _numeric

# Deliberately exclude last_order_date/last_purchase_date: those describe account
# recency, not a sequence of revenue transactions or reporting periods.
PERIOD_ALIASES = {
    "month", "period", "reporting_month", "transaction_date", "invoice_date",
    "order_date", "sale_date", "sales_date", "payment_date", "created_at",
}
REVENUE_ALIASES = {
    "revenue", "sales", "amount", "mrr", "arr", "total_revenue",
    "revenue_usd", "sales_amount", "transaction_amount", "invoice_amount",
    "payment_amount",
}
ANNUAL_OR_DEAL_ALIASES = {"annual_revenue", "annual_revenue_usd", "yearly_revenue", "deal_value", "contract_value"}


def answer_time_series_question(frame: pd.DataFrame, question: str, filename: str):
    q = re.sub(r"[^a-z0-9 ]+", " ", question.casefold())
    wants_anomaly = any(word in q for word in ("anomal", "outlier", "unusual", "spike", "drop"))
    wants_trend = any(word in q for word in ("trend", "over time", "monthly revenue", "revenue by month", "revenue each month"))
    if not (wants_anomaly or wants_trend):
        return None

    date_col = _find_column(frame.columns, PERIOD_ALIASES)
    revenue_col = _find_column(frame.columns, REVENUE_ALIASES)
    annual_col = _find_column(frame.columns, ANNUAL_OR_DEAL_ALIASES)
    if not date_col or not revenue_col or annual_col:
        reason = (
            "This dataset does not contain a recognized transaction/reporting-period date and transaction revenue column. "
            "A last-order date or annual company-revenue snapshot is not a valid monthly sales history."
        )
        return {
            "question": question, "supported": False, "intent": "unsupported_time_series",
            "answer": reason,
            "evidence": {"source_file": filename, "rows_analyzed": int(len(frame)), "columns_used": [], "calculation": "No time-series calculation was performed."},
            "limitations": ["Upload transaction-level rows with a transaction, invoice, order, sale, payment, or reporting-month date and a revenue/amount column."],
        }

    dates = pd.to_datetime(frame[date_col], errors="coerce", utc=True)
    amounts = _numeric(frame[revenue_col])
    valid = pd.DataFrame({"date": dates, "revenue": amounts}).dropna()
    if valid.empty:
        months = pd.DataFrame(columns=["period", "revenue"])
    else:
        valid["period"] = valid["date"].dt.to_period("M").astype(str)
        months = valid.groupby("period", as_index=False)["revenue"].sum().sort_values("period")
    evidence = {
        "source_file": filename,
        "rows_analyzed": int(len(valid)),
        "columns_used": [date_col, revenue_col],
        "calculation": "Parse valid dates, group transaction revenue by calendar month, and sum each month's values.",
    }
    if len(months) < (6 if wants_anomaly else 3):
        needed = 6 if wants_anomaly else 3
        return {
            "question": question, "supported": False, "intent": "insufficient_time_series",
            "answer": f"Only {len(months)} distinct valid months were found. At least {needed} months are required for this analysis.",
            "evidence": evidence,
            "limitations": ["No missing months were filled or estimated.", "The analysis uses only valid date and revenue rows."],
        }

    values = months["revenue"].astype(float)
    if wants_anomaly:
        median = float(values.median())
        mad = float((values - median).abs().median())
        if mad > 0:
            scores = 0.6745 * (values - median) / mad
            flagged = months.loc[scores.abs() > 3.5].copy()
            flagged["score"] = scores.loc[flagged.index]
        else:
            q1, q3 = float(values.quantile(0.25)), float(values.quantile(0.75))
            spread = q3 - q1
            if spread > 0:
                flagged = months.loc[(values < q1 - 1.5 * spread) | (values > q3 + 1.5 * spread)].copy()
            else:
                flagged = months.iloc[0:0].copy()
        if flagged.empty:
            answer = f"No unusual monthly revenue values were detected across {len(months)} months using a robust outlier threshold."
        else:
            details = "; ".join(f"{row.period}: {row.revenue:,.2f}" for row in flagged.itertuples())
            answer = f"Potential unusual revenue months: {details}. Review these periods against source transactions."
        return {
            "question": question, "supported": True, "intent": "monthly_revenue_anomalies",
            "answer": answer, "evidence": {
                **evidence,
                "calculation": "Aggregate revenue by month; flag modified z-scores above 3.5 using median absolute deviation, with a 1.5×IQR fallback when MAD is zero.",
            },
            "limitations": ["These are statistical outliers, not proof of fraud, error, or business cause.", "At least six distinct months are required."],
        }

    first = float(values.iloc[0])
    last = float(values.iloc[-1])
    change = ((last - first) / abs(first) * 100) if first else None
    direction = "increased" if last > first else "decreased" if last < first else "was unchanged"
    change_text = f" ({abs(change):,.1f}% {direction} from the first month)" if change is not None else ""
    sample = "; ".join(f"{row.period}: {row.revenue:,.2f}" for row in months.tail(12).itertuples())
    return {
        "question": question, "supported": True, "intent": "monthly_revenue_trend",
        "answer": f"Monthly revenue was {direction} across {len(months)} months{change_text}. Monthly totals: {sample}.",
        "evidence": evidence,
        "limitations": ["Monthly totals are sums of valid transaction rows; missing months are not estimated.", "This is descriptive history, not a forecast."],
    }
