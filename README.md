# Personal Expense & Budget Tracker

A full-stack personal finance web application built with **Python (Flask)**, **SQLite**, and **HTML5/CSS3/Vanilla JavaScript**. Supports expense CRUD operations, monthly budget alerts, category spending breakdowns, and CSV export.

## Features
- **Expense Management (CRUD):** Add, edit, filter (by month & category), and delete expenses stored in SQLite.
- **Monthly Budget Alerts:** Set per-month spending limits and receive instant over-budget alerts.
- **Category Breakdown:** Visual spending distribution across Food, Travel, Study, Bills, Shopping, and Other.
- **CSV Export:** Download filtered monthly expenses as a `.csv` file for spreadsheets.

## Setup & Run Locally
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python3 app.py
```
Open `http://127.0.0.1:5001` in your browser.

## Run Tests
```bash
pytest -v
```
