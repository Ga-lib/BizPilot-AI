from app.services.analytics import analyze_frame, demo_frame
import pandas as pd


def test_demo_metrics():
    result = analyze_frame(demo_frame())
    assert result['row_count'] == 12
    assert result['metrics']['latest_revenue'] == 32200
    assert len(result['monthly_revenue']) == 12
    assert result['dataset_profile'] == 'time_series'


def test_unknown_columns_do_not_create_fake_revenue():
    result = analyze_frame(pd.DataFrame({'colour': ['red', 'blue']}))
    assert 'latest_revenue' not in result['metrics']
    assert any('revenue' in note.lower() for note in result['notes'])


def test_company_portfolio_recognizes_annual_revenue_and_status():
    frame = pd.DataFrame({
        'Company_Name': ['A', 'B', 'C'],
        'Annual_Revenue_USD': [1_000_000, 2_000_000, 3_000_000],
        'Account_Status': ['Active', 'Pending Renewal', 'Inactive'],
        'Industry': ['Retail', 'Tech', 'Retail'],
        'Region': ['Asia', 'Europe', 'Asia'],
        'Employees': [10, 20, 30],
        'Last_Order_Date': ['2026-11-01', '2026-10-01', '2026-01-01'],
    })
    result = analyze_frame(frame)
    metrics = result['metrics']
    assert result['dataset_profile'] == 'company_portfolio'
    assert metrics['total_revenue'] == 6_000_000
    assert metrics['average_revenue'] == 2_000_000
    assert metrics['entity_count'] == 3
    assert metrics['active_accounts'] == 1
    assert metrics['pending_accounts'] == 1
    assert metrics['inactive_accounts'] == 1
    assert metrics['total_employees'] == 60
    assert result['revenue_by_industry'][0] == {'name': 'Retail', 'revenue': 4_000_000.0}
    assert result['revenue_by_region'][0] == {'name': 'Asia', 'revenue': 4_000_000.0}
    assert result['monthly_revenue'] == []


def test_last_order_date_is_not_misrepresented_as_revenue_time_series():
    frame = pd.DataFrame({
        'Company_Name': ['A', 'B'],
        'Annual_Revenue_USD': [100, 200],
        'Last_Order_Date': ['2026-11-01', '2026-11-20'],
    })
    result = analyze_frame(frame)
    assert result['monthly_revenue'] == []
    assert result['metrics']['latest_order_date'] == '2026-11-20'
    assert result['metrics']['stale_accounts_90d'] == 1
