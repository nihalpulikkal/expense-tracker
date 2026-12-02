import csv
from datetime import datetime, timezone
import io
import os
import re
import sqlite3
from typing import Any, Dict, List, Optional, Tuple

from flask import Flask, Response, jsonify, render_template, request

VALID_CATEGORIES = ("Food", "Travel", "Study", "Bills", "Shopping", "Other")
MONTH_PATTERN = re.compile(r"^\d{4}-(0[1-9]|1[0-2])$")
DATE_PATTERN = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def current_month() -> str:
    """Return current UTC year-month as YYYY-MM."""
    return datetime.now(timezone.utc).strftime("%Y-%m")


def get_db_connection(db_path: str) -> sqlite3.Connection:
    """Open a SQLite connection configured with Row access."""
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    return conn


def init_db(db_path: str) -> None:
    """Create expenses and monthly_budgets tables if they do not exist."""
    with get_db_connection(db_path) as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS expenses (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                amount REAL NOT NULL,
                category TEXT NOT NULL,
                expense_date TEXT NOT NULL,
                notes TEXT DEFAULT '',
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS monthly_budgets (
                month TEXT PRIMARY KEY,
                limit_amount REAL NOT NULL
            );

            CREATE INDEX IF NOT EXISTS idx_expenses_date ON expenses (expense_date);
            """
        )


def validate_expense_payload(payload: Dict[str, Any]) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
    """Validate and normalize expense creation/update input."""
    title = str(payload.get("title", "")).strip()
    if not title or len(title) > 100:
        return None, "Title is required and must be 100 characters or fewer."

    try:
        amount = round(float(payload.get("amount")), 2)
        if amount <= 0:
            raise ValueError
    except (TypeError, ValueError):
        return None, "Amount must be a positive number."

    category = str(payload.get("category", "")).strip()
    if category not in VALID_CATEGORIES:
        return None, f"Category must be one of: {', '.join(VALID_CATEGORIES)}."

    expense_date = str(payload.get("expense_date", "")).strip()
    if not DATE_PATTERN.match(expense_date):
        return None, "expense_date must follow YYYY-MM-DD format."
    try:
        datetime.strptime(expense_date, "%Y-%m-%d")
    except ValueError:
        return None, "expense_date is not a valid calendar date."

    notes = str(payload.get("notes", "")).strip()[:200]
    return {
        "title": title,
        "amount": amount,
        "category": category,
        "expense_date": expense_date,
        "notes": notes,
    }, None


def build_filter_clause(month: Optional[str], category: Optional[str]) -> Tuple[str, List[Any]]:
    """Build SQL WHERE clause and parameters for optional month/category filters."""
    clauses: List[str] = []
    params: List[Any] = []
    if month:
        clauses.append("substr(expense_date, 1, 7) = ?")
        params.append(month)
    if category and category != "All":
        clauses.append("category = ?")
        params.append(category)
    where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    return where_sql, params


def serialize_expense(row: sqlite3.Row) -> Dict[str, Any]:
    """Convert an expense SQLite row to a JSON-serializable dict."""
    return {
        "id": row["id"],
        "title": row["title"],
        "amount": row["amount"],
        "category": row["category"],
        "expense_date": row["expense_date"],
        "notes": row["notes"],
        "created_at": row["created_at"],
    }


def create_app(db_path: Optional[str] = None) -> Flask:
    """Application factory creating and configuring the Expense Tracker app."""
    app = Flask(__name__)
    resolved_db = db_path or os.environ.get(
        "EXPENSE_TRACKER_DB",
        os.path.join(os.path.dirname(os.path.abspath(__file__)), "expenses.db"),
    )
    app.config["DB_PATH"] = resolved_db
    init_db(resolved_db)

    @app.get("/")
    def index():
        return render_template("index.html", categories=VALID_CATEGORIES)

    @app.get("/health")
    def health():
        return jsonify({"status": "ok"}), 200

    @app.get("/api/expenses")
    def list_expenses():
        month = request.args.get("month", "").strip() or None
        category = request.args.get("category", "").strip() or None
        if month and not MONTH_PATTERN.match(month):
            return jsonify({"error": "month must follow YYYY-MM format."}), 400

        where_sql, params = build_filter_clause(month, category)
        with get_db_connection(app.config["DB_PATH"]) as conn:
            rows = conn.execute(
                f"SELECT * FROM expenses {where_sql} ORDER BY expense_date DESC, id DESC",
                params,
            ).fetchall()
        return jsonify({"expenses": [serialize_expense(r) for r in rows]}), 200

    @app.post("/api/expenses")
    def create_expense():
        payload = request.get_json(silent=True) or {}
        cleaned, err = validate_expense_payload(payload)
        if err:
            return jsonify({"error": err}), 400

        now_iso = datetime.now(timezone.utc).isoformat()
        with get_db_connection(app.config["DB_PATH"]) as conn:
            cursor = conn.execute(
                """
                INSERT INTO expenses (title, amount, category, expense_date, notes, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    cleaned["title"],
                    cleaned["amount"],
                    cleaned["category"],
                    cleaned["expense_date"],
                    cleaned["notes"],
                    now_iso,
                ),
            )
            row = conn.execute(
                "SELECT * FROM expenses WHERE id = ?", (cursor.lastrowid,)
            ).fetchone()
        return jsonify(serialize_expense(row)), 201

    @app.put("/api/expenses/<int:expense_id>")
    def update_expense(expense_id: int):
        payload = request.get_json(silent=True) or {}
        cleaned, err = validate_expense_payload(payload)
        if err:
            return jsonify({"error": err}), 400

        with get_db_connection(app.config["DB_PATH"]) as conn:
            cursor = conn.execute(
                """
                UPDATE expenses
                SET title = ?, amount = ?, category = ?, expense_date = ?, notes = ?
                WHERE id = ?
                """,
                (
                    cleaned["title"],
                    cleaned["amount"],
                    cleaned["category"],
                    cleaned["expense_date"],
                    cleaned["notes"],
                    expense_id,
                ),
            )
            if cursor.rowcount == 0:
                return jsonify({"error": "Expense not found."}), 404
            row = conn.execute(
                "SELECT * FROM expenses WHERE id = ?", (expense_id,)
            ).fetchone()
        return jsonify(serialize_expense(row)), 200

    @app.delete("/api/expenses/<int:expense_id>")
    def delete_expense(expense_id: int):
        with get_db_connection(app.config["DB_PATH"]) as conn:
            cursor = conn.execute("DELETE FROM expenses WHERE id = ?", (expense_id,))
            if cursor.rowcount == 0:
                return jsonify({"error": "Expense not found."}), 404
        return jsonify({"deleted": expense_id}), 200

    @app.put("/api/budget")
    def set_budget():
        payload = request.get_json(silent=True) or {}
        month = str(payload.get("month", current_month())).strip()
        if not MONTH_PATTERN.match(month):
            return jsonify({"error": "month must follow YYYY-MM format."}), 400
        try:
            limit_amount = round(float(payload.get("limit_amount")), 2)
            if limit_amount <= 0:
                raise ValueError
        except (TypeError, ValueError):
            return jsonify({"error": "limit_amount must be a positive number."}), 400

        with get_db_connection(app.config["DB_PATH"]) as conn:
            conn.execute(
                """
                INSERT INTO monthly_budgets (month, limit_amount)
                VALUES (?, ?)
                ON CONFLICT(month) DO UPDATE SET limit_amount = excluded.limit_amount
                """,
                (month, limit_amount),
            )
        return jsonify({"month": month, "limit_amount": limit_amount}), 200

    @app.get("/api/summary")
    def get_summary():
        month = request.args.get("month", "").strip() or current_month()
        if not MONTH_PATTERN.match(month):
            return jsonify({"error": "month must follow YYYY-MM format."}), 400

        with get_db_connection(app.config["DB_PATH"]) as conn:
            total_row = conn.execute(
                "SELECT COALESCE(SUM(amount), 0) AS total FROM expenses WHERE substr(expense_date, 1, 7) = ?",
                (month,),
            ).fetchone()
            cat_rows = conn.execute(
                """
                SELECT category, ROUND(SUM(amount), 2) AS total
                FROM expenses
                WHERE substr(expense_date, 1, 7) = ?
                GROUP BY category
                ORDER BY total DESC
                """,
                (month,),
            ).fetchall()
            budget_row = conn.execute(
                "SELECT limit_amount FROM monthly_budgets WHERE month = ?", (month,)
            ).fetchone()

        total_spent = round(float(total_row["total"]), 2)
        budget_limit = round(float(budget_row["limit_amount"]), 2) if budget_row else None
        remaining = round(budget_limit - total_spent, 2) if budget_limit is not None else None
        over_budget = bool(budget_limit is not None and total_spent > budget_limit)

        return jsonify(
            {
                "month": month,
                "total_spent": total_spent,
                "budget_limit": budget_limit,
                "remaining": remaining,
                "over_budget": over_budget,
                "by_category": [
                    {"category": row["category"], "total": row["total"]} for row in cat_rows
                ],
            }
        ), 200

    @app.get("/api/expenses/export")
    def export_csv():
        month = request.args.get("month", "").strip() or None
        category = request.args.get("category", "").strip() or None
        if month and not MONTH_PATTERN.match(month):
            return jsonify({"error": "month must follow YYYY-MM format."}), 400

        where_sql, params = build_filter_clause(month, category)
        with get_db_connection(app.config["DB_PATH"]) as conn:
            rows = conn.execute(
                f"SELECT id, title, amount, category, expense_date, notes FROM expenses {where_sql} ORDER BY expense_date DESC, id DESC",
                params,
            ).fetchall()

        buffer = io.StringIO()
        writer = csv.writer(buffer)
        writer.writerow(["ID", "Title", "Amount", "Category", "Date", "Notes"])
        for row in rows:
            writer.writerow(
                [row["id"], row["title"], row["amount"], row["category"], row["expense_date"], row["notes"]]
            )

        filename = f"expenses_{month or 'all'}.csv"
        return Response(
            buffer.getvalue(),
            mimetype="text/csv",
            headers={"Content-Disposition": f"attachment; filename={filename}"},
        )

    return app


app = create_app()

if __name__ == "__main__":
    app.run(debug=True, port=5001)
