import pandas as pd
from fastapi.testclient import TestClient

from app.main import app
from app.services.analyst import answer_question


def portfolio_frame():
    return pd.DataFrame(
        {
            "Company_Name": ["Aster", "Boreal", "Cinder", "Aster"],
            "Annual_Revenue_USD": [1_000_000, 2_000_000, 3_000_000, 500_000],
            "Account_Status": ["Active", "Pending Renewal", "Inactive", "Active"],
            "Industry": ["Retail", "Technology", "Retail", "Retail"],
            "Region": ["Asia", "Europe", "Asia", "Asia"],
            "Employees": [10, 20, 30, 5],
            "Last_Order_Date": ["2026-11-01", "2026-10-01", "2026-01-01", "2026-10-15"],
        }
    )


def test_total_revenue_answer_includes_calculation_evidence():
    result = answer_question(portfolio_frame(), "What is the total revenue?", "portfolio.csv")
    assert result["supported"] is True
    assert result["intent"] == "total_revenue"
    assert "$6,500,000 USD" in result["answer"]
    assert result["evidence"]["source_file"] == "portfolio.csv"
    assert result["evidence"]["columns_used"] == ["Annual_Revenue_USD"]


def test_highest_revenue_company_combines_duplicate_company_rows():
    result = answer_question(portfolio_frame(), "Which company has the highest revenue?", "portfolio.csv")
    assert result["intent"] == "company_revenue_ranking"
    assert "Cinder" in result["answer"]
    assert "$3,000,000 USD" in result["answer"]



def test_average_revenue_per_company_aggregates_duplicate_company_rows():
    result = answer_question(portfolio_frame(), "What is the average revenue per company?", "portfolio.csv")
    assert result["intent"] == "average_revenue_per_company"
    assert "3 distinct companies" in result["answer"]
    assert "$2,166,666.67 USD" in result["answer"]


def test_revenue_by_industry_is_grouped_from_source_rows():
    result = answer_question(portfolio_frame(), "Which industry has the highest revenue?", "portfolio.csv")
    assert result["intent"] == "revenue_by_industry"
    assert "Retail" in result["answer"]
    assert "$4,500,000 USD" in result["answer"]


def test_account_status_question_counts_source_rows():
    result = answer_question(portfolio_frame(), "How many active accounts?", "portfolio.csv")
    assert result["intent"] == "active_accounts"
    assert "2 active accounts" in result["answer"]


def test_employee_total_is_calculated_from_detected_column():
    result = answer_question(portfolio_frame(), "What is the total employee count?", "portfolio.csv")
    assert result["intent"] == "total_employees"
    assert "65" in result["answer"]


def test_unsupported_forecast_is_not_fabricated():
    result = answer_question(portfolio_frame(), "Forecast next year's revenue", "portfolio.csv")
    assert result["supported"] is False
    assert result["intent"] == "unsupported"
    assert "can't answer" in result["answer"]


def test_analyst_endpoint_requires_authentication():
    client = TestClient(app)
    response = client.post(
        "/api/v1/analytics/ask",
        json={"organization_id": "b20d0159-dbbe-4fdb-8d04-7cce3b94c86b", "question": "Total revenue?"},
    )
    assert response.status_code == 401
