# Personal Expense & Budget Tracker

A full-stack personal finance web application built with **Python (Flask)**, **SQLite**, and **HTML5 / CSS3 / Vanilla JavaScript**. It supports full expense CRUD operations, monthly budget tracking with automatic over-budget alerts, category spending breakdowns, and filtered CSV exports.

---

## Photographs

### Dashboard Overview & Category Breakdown
![Expense Tracker Dashboard](screenshots/dashboard.png)

### Over-Budget Alert & Inline Edit Mode
![Over-Budget Alert and Edit Mode](screenshots/budget-alert-and-edit.png)

---

## Features

- **Expense Management (CRUD):** Add, edit, filter (by month `YYYY-MM` and category), and delete expenses persisted in SQLite.
- **Validated Categories & Inputs:** Enforces positive numeric amounts (rounded to 2 decimal places), valid calendar dates (`YYYY-MM-DD`), title length (`<= 100`), notes length (`<= 200`), and one of 6 categories (`Food`, `Travel`, `Study`, `Bills`, `Shopping`, `Other`).
- **Monthly Budget Alerts:** Save a monthly spending limit per `YYYY-MM` month; the dashboard calculates remaining balance and displays a warning banner whenever `total_spent > budget_limit`.
- **Category Breakdown Bars:** Aggregates monthly totals per category in SQL (`GROUP BY category`) and renders percentage progress bars.
- **CSV Export:** Downloads filtered expense records as `expenses_<month|all>.csv` using Python's `csv` module.

---

## Architecture & How It Works

1. **Application Factory (`app.py`):** `create_app(db_path=None)` configures Flask, resolves the database location (`EXPENSE_TRACKER_DB` env var or local `expenses.db`), and initializes the schema via `init_db()`.
2. **Database Schema (SQLite):**
   - `expenses`: stores `id`, `title`, `amount`, `category`, `expense_date` (indexed via `idx_expenses_date`), `notes`, and `created_at`.
   - `monthly_budgets`: stores `month` (`YYYY-MM`, primary key) and `limit_amount`, updated via SQLite `ON CONFLICT(month) DO UPDATE`.
3. **Server-Side Aggregation (`GET /api/summary`):** Computes `total_spent`, `by_category`, `budget_limit`, `remaining`, and `over_budget` in a single request for the selected month.
4. **Frontend (`templates/index.html`, `static/app.js`, `static/style.css`):**
   - Defaults the month filter and expense date picker to today's date (`YYYY-MM` / `YYYY-MM-DD`).
   - `refreshDashboard()` fetches `/api/summary` and `/api/expenses` in parallel using `Promise.all`, updates the summary cards, alert banner, category bars, table rows, and the dynamic CSV export link.
   - Clicking **Edit** populates the left-side form and switches submission from `POST /api/expenses` to `PUT /api/expenses/<id>`.

---

## Project Structure

```text
expense-tracker/
├── app.py                   # Flask app factory, SQLite schema, validation, and REST/CSV endpoints
├── conftest.py              # Pytest path configuration
├── requirements.txt         # Python dependencies (Flask, Pytest)
├── templates/
│   └── index.html           # Jinja2 dashboard template
├── static/
│   ├── app.js               # Dashboard state, Fetch API calls, and DOM updates
│   └── style.css            # Responsive UI styling
├── tests/
│   └── test_app.py          # Pytest integration suite (4 tests)
├── screenshots/
│   ├── dashboard.png        # Normal dashboard state screenshot
│   └── budget-alert-and-edit.png  # Over-budget alert & edit form screenshot
└── README.md
```

---

## Prerequisites

- **Python 3.9+** (`python3 --version`)
- **pip** and `venv` module (included in standard Python 3)

---

## Step-by-Step Implementation & Local Setup

### 1. Navigate to the project directory
```bash
cd expense-tracker
```

### 2. Create and activate a virtual environment
```bash
python3 -m venv .venv
source .venv/bin/activate
```
*(On Windows PowerShell: `.venv\Scripts\Activate.ps1`)*

### 3. Install dependencies
```bash
pip install -r requirements.txt
```

### 4. (Optional) Choose a custom database path
By default, SQLite creates `expenses.db` in `expense-tracker/`. To override it:
```bash
export EXPENSE_TRACKER_DB=/path/to/custom_expenses.db
```

### 5. Run the Flask development server
```bash
python3 app.py
```
The server initializes the SQLite tables automatically and starts on **`http://127.0.0.1:5001`**.

---

## Testing Guide

### A. Run Automated Tests (`pytest`)
All tests run against temporary SQLite databases created by Pytest's `tmp_path` fixture:
```bash
pytest -v
```
What the 4 tests verify:
1. `test_crud_expense_lifecycle` — Creates an expense (`201`), filters by month & category, updates it (`200`), and deletes it (`200`).
2. `test_monthly_budget_and_over_budget_alert` — Sets a `₹1000` budget, logs `₹1150` across two categories, and confirms `remaining == -150.0` and `over_budget is True`.
3. `test_csv_export` — Verifies `GET /api/expenses/export` returns `text/csv` containing the logged expense rows.
4. `test_rejects_invalid_expense_input` — Rejects negative amounts and unknown categories with `400`.

### B. Manual Browser Walkthrough
1. Start the server (`python3 app.py`) and open `http://127.0.0.1:5001`.
2. Under **Monthly Budget & Breakdown**, enter `2000` and click **Save Budget**.
3. Add two expenses (e.g., `Hostel Mess` for `₹1400` in `Food`, and `Algorithms Book` for `₹850` in `Study`).
4. Verify the red **Budget Alert** banner appears (`₹2250.00` exceeded `₹2000.00`), **Remaining** shows `₹-250.00`, and the category breakdown bars update.
5. Click **Edit** on a row, lower its amount so total spending drops below `₹2000`, and click **Update Expense** — the alert disappears.
6. Test the **Category Filter** dropdown and click **Export CSV** to download your filtered spreadsheet.

### C. Quick REST API Testing with `curl`
```bash
# 1. Health check
curl http://127.0.0.1:5001/health

# 2. Set monthly budget for December 2026
curl -X PUT http://127.0.0.1:5001/api/budget \
  -H "Content-Type: application/json" \
  -d '{"month": "2026-12", "limit_amount": 3000}'

# 3. Create an expense
curl -X POST http://127.0.0.1:5001/api/expenses \
  -H "Content-Type: application/json" \
  -d '{"title": "Campus Coffee", "amount": 120, "category": "Food", "expense_date": "2026-12-03", "notes": "Study break"}'

# 4. Get monthly summary & category breakdown
curl "http://127.0.0.1:5001/api/summary?month=2026-12"

# 5. Export filtered CSV
curl "http://127.0.0.1:5001/api/expenses/export?month=2026-12&category=Food"
```

---

## API Reference

| Method | Endpoint | Description | Request / Query | Success Status |
| :--- | :--- | :--- | :--- | :--- |
| `GET` | `/` | Render expense dashboard UI | — | `200` |
| `GET` | `/health` | Service health check | — | `200` |
| `GET` | `/api/expenses` | List expenses sorted by date desc | Query: `month` (`YYYY-MM`), `category` | `200` |
| `POST` | `/api/expenses` | Create a new expense | JSON: `title`, `amount`, `category`, `expense_date`, `notes` (opt) | `201` |
| `PUT` | `/api/expenses/<id>` | Update an existing expense | JSON: same payload as `POST` | `200` |
| `DELETE` | `/api/expenses/<id>` | Delete an expense | — | `200` |
| `PUT` | `/api/budget` | Create or update monthly budget limit | JSON: `month` (`YYYY-MM`), `limit_amount` | `200` |
| `GET` | `/api/summary` | Monthly totals, remaining budget, category breakdown | Query: `month` (`YYYY-MM`, defaults to current UTC month) | `200` |
| `GET` | `/api/expenses/export` | Download filtered expenses as CSV | Query: `month`, `category` | `200` (`text/csv`) |
