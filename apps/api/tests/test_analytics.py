from app.services.analytics import analyze_frame, demo_frame
import pandas as pd


def test_demo_metrics():
    result = analyze_frame(demo_frame())
    assert result['row_count'] == 12
    assert result['metrics']['latest_revenue'] == 32200
    assert len(result['monthly_revenue']) == 12


def test_unknown_columns_do_not_create_fake_revenue():
    result = analyze_frame(pd.DataFrame({'colour':['red','blue']}))
    assert 'latest_revenue' not in result['metrics']
    assert any('revenue' in note.lower() for note in result['notes'])
