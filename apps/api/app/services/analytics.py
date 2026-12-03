from __future__ import annotations

import re
import numpy as np
import pandas as pd


def demo_frame():
    rows = [('2026-01',18200,124,8),('2026-02',19400,129,7),('2026-03',20100,133,9),('2026-04',21500,141,6),('2026-05',22900,148,7),('2026-06',24100,154,5),('2026-07',25600,161,8),('2026-08',26300,166,6),('2026-09',27900,174,7),('2026-10',29100,181,5),('2026-11',30700,190,6),('2026-12',32200,198,5)]
    return pd.DataFrame(rows, columns=['month','revenue','active_customers','churned_customers'])


def _key(value: object) -> str:
    return re.sub(r'[^a-z0-9]+', '_', str(value).strip().lower()).strip('_')


def _find_column(columns, aliases):
    normalized = {_key(column): column for column in columns}
    for alias in aliases:
        if alias in normalized:
            return normalized[alias]
    return None


def _numeric(series: pd.Series) -> pd.Series:
    if pd.api.types.is_numeric_dtype(series):
        return pd.to_numeric(series, errors='coerce')
    cleaned = series.astype(str).str.replace(r'[$,£€\\s]', '', regex=True)
    return pd.to_numeric(cleaned, errors='coerce')


def _breakdown(frame: pd.DataFrame, dimension: str | None, revenue: str | None):
    if not dimension or not revenue:
        return []
    values = frame[[dimension, revenue]].copy()
    values[revenue] = _numeric(values[revenue])
    values[dimension] = values[dimension].fillna('Unknown').astype(str).str.strip().replace('', 'Unknown')
    grouped = values.dropna(subset=[revenue]).groupby(dimension, as_index=False)[revenue].sum()
    grouped = grouped.sort_values(revenue, ascending=False).head(12)
    return [{'name': str(row[dimension]), 'revenue': round(float(row[revenue]), 2)} for _, row in grouped.iterrows()]


def analyze_frame(frame: pd.DataFrame):
    clean = frame.copy()
    clean.columns = [str(c).strip() for c in clean.columns]
    numeric = clean.select_dtypes(include='number')
    metrics = {'numeric_columns': list(numeric.columns), 'missing_cells': int(clean.isna().sum().sum())}
    notes = []

    revenue = _find_column(clean.columns, {
        'revenue', 'sales', 'amount', 'mrr', 'arr', 'annual_revenue',
        'annual_revenue_usd', 'yearly_revenue', 'total_revenue', 'revenue_usd',
        'sales_amount', 'deal_value', 'contract_value'
    })
    customers = _find_column(clean.columns, {'active_customers', 'customers', 'customer_count'})
    churn = _find_column(clean.columns, {'churned_customers', 'churn', 'churned'})
    date = _find_column(clean.columns, {'month', 'date', 'period', 'created_at', 'order_date', 'invoice_date', 'transaction_date'})
    company = _find_column(clean.columns, {'company_name', 'company', 'customer_name', 'account_name', 'customer', 'client_name'})
    status = _find_column(clean.columns, {'account_status', 'status', 'customer_status', 'subscription_status'})
    industry = _find_column(clean.columns, {'industry', 'sector', 'business_type'})
    region = _find_column(clean.columns, {'region', 'country', 'market', 'territory', 'location'})
    employees = _find_column(clean.columns, {'employees', 'employee_count', 'staff_count', 'number_of_employees'})
    last_order = _find_column(clean.columns, {'last_order_date', 'last_purchase_date', 'last_activity_date'})

    revenue_values = None
    if revenue:
        revenue_values = _numeric(clean[revenue])
        valid_revenue = revenue_values.dropna()
        if not valid_revenue.empty:
            latest = float(valid_revenue.iloc[-1])
            previous = float(valid_revenue.iloc[-2]) if len(valid_revenue) > 1 else None
            metrics['latest_revenue'] = round(latest, 2)
            metrics['total_revenue'] = round(float(valid_revenue.sum()), 2)
            metrics['average_revenue'] = round(float(valid_revenue.mean()), 2)
            metrics['revenue_change_pct'] = round((latest - previous) / abs(previous) * 100, 2) if previous else None
            metrics['revenue_label'] = 'Annual revenue' if 'annual' in _key(revenue) or 'yearly' in _key(revenue) else 'Revenue'
            metrics['revenue_unit'] = 'USD' if 'usd' in _key(revenue) else 'currency'
    else:
        notes.append('No recognized numeric revenue column found; revenue KPIs are unavailable.')

    if customers:
        vals = _numeric(clean[customers]).dropna()
        if not vals.empty:
            metrics['active_customers'] = int(vals.iloc[-1])
    elif not status:
        notes.append('No recognized active-customer or account-status column found.')

    if churn and customers:
        base = _numeric(clean[customers]).replace(0, np.nan)
        rates = (_numeric(clean[churn]) / base * 100).dropna()
        if not rates.empty:
            metrics['latest_churn_rate_pct'] = round(float(rates.iloc[-1]), 2)

    entity_count = int(clean[company].nunique(dropna=True)) if company else int(len(clean))
    metrics['entity_count'] = entity_count
    metrics['entity_label'] = 'Companies' if company else 'Records'
    if employees:
        employee_values = _numeric(clean[employees]).dropna()
        if not employee_values.empty:
            metrics['total_employees'] = int(employee_values.sum())
            metrics['average_employees'] = round(float(employee_values.mean()), 1)

    if status:
        status_values = clean[status].fillna('Unknown').astype(str).str.strip()
        status_counts = status_values.replace('', 'Unknown').value_counts()
        metrics['account_status_counts'] = {str(k): int(v) for k, v in status_counts.items()}
        active_count = int(status_values.str.casefold().eq('active').sum())
        if active_count or status_values.str.casefold().eq('active').any():
            metrics['active_accounts'] = active_count
        pending_count = int(status_values.str.casefold().str.contains('pending|renew', regex=True).sum())
        inactive_count = int(status_values.str.casefold().str.contains('inactive|closed|cancel', regex=True).sum())
        metrics['pending_accounts'] = pending_count
        metrics['inactive_accounts'] = inactive_count

    if last_order:
        parsed = pd.to_datetime(clean[last_order], errors='coerce', utc=True).dropna()
        if not parsed.empty:
            reference = parsed.max()
            ages = (reference - pd.to_datetime(clean[last_order], errors='coerce', utc=True)).dt.days.dropna()
            metrics['latest_order_date'] = reference.strftime('%Y-%m-%d')
            metrics['median_days_since_order'] = round(float(ages.median()), 1)
            metrics['stale_accounts_90d'] = int((ages > 90).sum())
            metrics['date_recency_reference'] = 'latest order date in this dataset'
    elif date and date != 'month':
        parsed = pd.to_datetime(clean[date], errors='coerce', utc=True).dropna()
        if not parsed.empty:
            metrics['date_range_start'] = parsed.min().strftime('%Y-%m-%d')
            metrics['date_range_end'] = parsed.max().strftime('%Y-%m-%d')

    monthly = []
    if revenue and date and date != last_order:
        temp = pd.DataFrame({'period': clean[date].astype(str), 'revenue': revenue_values})
        temp = temp.dropna(subset=['revenue']).tail(24)
        monthly = [{'period': str(row.period), 'revenue': round(float(row.revenue), 2)} for row in temp.itertuples(index=False)]
    elif revenue and date == 'month':
        monthly = [{'period': str(i + 1), 'revenue': round(float(v), 2)} for i, v in enumerate(revenue_values.dropna().tail(24))]

    if revenue_values is not None:
        if industry:
            metrics['revenue_by_industry'] = _breakdown(clean.assign(**{revenue: revenue_values}), industry, revenue)
        if region:
            metrics['revenue_by_region'] = _breakdown(clean.assign(**{revenue: revenue_values}), region, revenue)

    summaries = {}
    for col in numeric.columns:
        s = _numeric(clean[col]).dropna()
        if col != revenue and not s.empty:
            summaries[col] = {'mean': round(float(s.mean()), 2), 'min': round(float(s.min()), 2), 'max': round(float(s.max()), 2)}
    if summaries:
        metrics['numeric_summaries'] = summaries

    if revenue and not monthly and not metrics.get('revenue_by_industry') and not metrics.get('revenue_by_region'):
        notes.append('Revenue was detected, but no valid date or category field was available for a chart.')
    if not revenue and not monthly:
        notes.append('No revenue chart could be created from the detected columns.')

    profile = 'company_portfolio' if company or status or industry or region else 'time_series' if monthly else 'general'
    return {
        'row_count': int(len(clean)),
        'columns': list(clean.columns),
        'metrics': metrics,
        'monthly_revenue': monthly,
        'revenue_by_industry': metrics.get('revenue_by_industry', []),
        'revenue_by_region': metrics.get('revenue_by_region', []),
        'dataset_profile': profile,
        'notes': notes,
    }
