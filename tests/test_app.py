import pytest

from app import create_app


@pytest.fixture()
def client(tmp_path):
    db_file = tmp_path / "test_expenses.db"
    flask_app = create_app(str(db_file))
    flask_app.config["TESTING"] = True
    with flask_app.test_client() as test_client:
        yield test_client


def test_crud_expense_lifecycle(client):
    create_res = client.post(
        "/api/expenses",
        json={
            "title": "Algorithms Textbook",
            "amount": 540.5,
            "category": "Study",
            "expense_date": "2026-12-01",
            "notes": "CLRS reference",
        },
    )
    assert create_res.status_code == 201
    created = create_res.get_json()
    expense_id = created["id"]
    assert created["amount"] == 540.5

    list_res = client.get("/api/expenses?month=2026-12&category=Study")
    assert list_res.status_code == 200
    assert len(list_res.get_json()["expenses"]) == 1

    update_res = client.put(
        f"/api/expenses/{expense_id}",
        json={
            "title": "Algorithms Textbook (Used)",
            "amount": 350.0,
            "category": "Study",
            "expense_date": "2026-12-01",
        },
    )
    assert update_res.status_code == 200
    assert update_res.get_json()["amount"] == 350.0

    del_res = client.delete(f"/api/expenses/{expense_id}")
    assert del_res.status_code == 200
    after_list = client.get("/api/expenses?month=2026-12")
    assert len(after_list.get_json()["expenses"]) == 0


def test_monthly_budget_and_over_budget_alert(client):
    client.put("/api/budget", json={"month": "2026-12", "limit_amount": 1000})
    client.post(
        "/api/expenses",
        json={
            "title": "Groceries",
            "amount": 600,
            "category": "Food",
            "expense_date": "2026-12-02",
        },
    )
    client.post(
        "/api/expenses",
        json={
            "title": "Bus Pass",
            "amount": 550,
            "category": "Travel",
            "expense_date": "2026-12-03",
        },
    )

    summary_res = client.get("/api/summary?month=2026-12")
    assert summary_res.status_code == 200
    summary = summary_res.get_json()
    assert summary["total_spent"] == 1150.0
    assert summary["remaining"] == -150.0
    assert summary["over_budget"] is True
    assert len(summary["by_category"]) == 2


def test_csv_export(client):
    client.post(
        "/api/expenses",
        json={
            "title": "Internet Bill",
            "amount": 799,
            "category": "Bills",
            "expense_date": "2026-12-02",
        },
    )
    res = client.get("/api/expenses/export?month=2026-12")
    assert res.status_code == 200
    assert res.mimetype == "text/csv"
    body = res.data.decode("utf-8")
    assert "Internet Bill" in body
    assert "799.0" in body


def test_rejects_invalid_expense_input(client):
    bad_amount = client.post(
        "/api/expenses",
        json={
            "title": "Coffee",
            "amount": -50,
            "category": "Food",
            "expense_date": "2026-12-02",
        },
    )
    assert bad_amount.status_code == 400

    bad_cat = client.post(
        "/api/expenses",
        json={
            "title": "Coffee",
            "amount": 50,
            "category": "InvalidCat",
            "expense_date": "2026-12-02",
        },
    )
    assert bad_cat.status_code == 400
