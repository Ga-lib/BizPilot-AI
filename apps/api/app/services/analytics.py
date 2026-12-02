from __future__ import annotations
import numpy as np
import pandas as pd


def demo_frame():
    rows = [('2026-01',18200,124,8),('2026-02',19400,129,7),('2026-03',20100,133,9),('2026-04',21500,141,6),('2026-05',22900,148,7),('2026-06',24100,154,5),('2026-07',25600,161,8),('2026-08',26300,166,6),('2026-09',27900,174,7),('2026-10',29100,181,5),('2026-11',30700,190,6),('2026-12',32200,198,5)]
    return pd.DataFrame(rows, columns=['month','revenue','active_customers','churned_customers'])


def analyze_frame(frame: pd.DataFrame):
    clean = frame.copy()
    clean.columns = [str(c).strip() for c in clean.columns]
    numeric = clean.select_dtypes(include='number')
    metrics = {'numeric_columns':list(numeric.columns), 'missing_cells':int(clean.isna().sum().sum())}
    notes = []
    revenue = next((c for c in clean.columns if c.lower() in {'revenue','sales','amount','mrr'}), None)
    customers = next((c for c in clean.columns if c.lower() in {'active_customers','customers','customer_count'}), None)
    churn = next((c for c in clean.columns if c.lower() in {'churned_customers','churn','churned'}), None)
    date = next((c for c in clean.columns if c.lower() in {'month','date','period','created_at'}), None)
    if revenue and pd.api.types.is_numeric_dtype(clean[revenue]):
        values = pd.to_numeric(clean[revenue], errors='coerce').dropna()
        if not values.empty:
            latest = float(values.iloc[-1]); previous = float(values.iloc[-2]) if len(values)>1 else None
            metrics['latest_revenue'] = round(latest,2)
            metrics['total_revenue'] = round(float(values.sum()),2)
            metrics['revenue_change_pct'] = round((latest-previous)/abs(previous)*100,2) if previous else None
    else: notes.append('No recognized numeric revenue column found; revenue KPIs are unavailable.')
    if customers and pd.api.types.is_numeric_dtype(clean[customers]):
        vals = pd.to_numeric(clean[customers], errors='coerce').dropna()
        if not vals.empty: metrics['active_customers'] = int(vals.iloc[-1])
    else: notes.append('No recognized active-customer column found.')
    if churn and customers:
        base = pd.to_numeric(clean[customers], errors='coerce').replace(0,np.nan)
        rates = (pd.to_numeric(clean[churn],errors='coerce')/base*100).dropna()
        if not rates.empty: metrics['latest_churn_rate_pct'] = round(float(rates.iloc[-1]),2)
    monthly = []
    if revenue and date:
        monthly = [{'period':str(r[date]),'revenue':round(float(r[revenue]),2)} for _,r in clean[[date,revenue]].dropna().tail(24).iterrows()]
    elif revenue:
        monthly = [{'period':str(i+1),'revenue':round(float(v),2)} for i,v in enumerate(clean[revenue].dropna().tail(24))]
    summaries = {}
    for col in numeric.columns:
        s = pd.to_numeric(clean[col],errors='coerce').dropna()
        if col != revenue and not s.empty: summaries[col] = {'mean':round(float(s.mean()),2),'min':round(float(s.min()),2),'max':round(float(s.max()),2)}
    if summaries: metrics['numeric_summaries'] = summaries
    if not monthly: notes.append('No time-series chart could be created from the detected columns.')
    return {'row_count':int(len(clean)),'columns':list(clean.columns),'metrics':metrics,'monthly_revenue':monthly,'notes':notes}
