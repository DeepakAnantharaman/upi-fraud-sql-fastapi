# UPI Fraud Detection in SQL (FastAPI)

**Author:** Deepak A

A SQL-first project that builds a synthetic UPI payments database in SQLite, detects fraud with plain SQL rules, and shows the results in a small web dashboard served by **FastAPI**.

> All data is made up (random seed 42), so the results are identical on every computer. No real customer or payment data is used.

## What the project does

- **Builds a database** (`fraud.db`) with 1,000 customers, 1,000 payees and about 20,400 payments over 30 days.
- **Plants two fraud patterns** in the data:
  - *Account takeover*: a new phone, at night, a burst of big payments to mule accounts.
  - *Mule scam*: many victims paying one "mule" account within a few days.
- **Detects fraud with 6 SQL rules** (views in `sql/views.sql`): new device + big amount, night + new receiver, velocity (3+ payments in 10 min), amount spike (5x usual), mule payee, blocklisted receiver. Each payment gets a risk score and a decision: `APPROVE`, `STEP_UP` or `DECLINE`.
- **Evaluates the rules** against the hidden answer key (`is_fraud`): about 93.8% precision and 85.5% recall (360 of 421 fraud payments caught, 24 false alarms).
- **Shows it all in a web app**: dashboard, searchable payments table, and a read-only SQL playground.

## SQL concepts used

Constraints (`CHECK`, `FOREIGN KEY`), indexes, triggers (blocked-customer check and audit log), views, CTEs, window functions (running totals, moving average, `LAG`, `RANK`), joins, aggregation, and `EXPLAIN QUERY PLAN` for performance.

## Project structure

```
upi-fraud-sql-fastapi/
├── app.py              FastAPI app (dashboard + JSON API)
├── build_db.py         creates fraud.db: schema, synthetic data, views
├── run_queries.py      runs every query in queries/ and saves CSVs to results/
├── tests.py            database tests: data, constraints, triggers, rules
├── tests_api.py        API tests: endpoints, filters, read-only SQL playground
├── requirements.txt    runtime dependencies
├── requirements-dev.txt  adds httpx for the API tests
├── LICENSE             MIT
├── .github/workflows/ci.yml   runs both test files on every push
├── sql/
│   ├── schema.sql      tables, indexes, triggers
│   └── views.sql       v_txn_features and v_decisions (the fraud rules)
├── queries/            01 data quality, 02 KPIs, 03 fraud patterns,
│                       04 rules evaluation, 05 performance
├── results/            saved CSV output of the queries
├── static/             app.js, style.css
└── templates/          index.html
```

## Results

| Measure | Value |
|---------|-------|
| Payments / fraud payments | 20,421 / 421 (2.1%) |
| Fraud caught (DECLINE or STEP_UP) | 360 of 421 |
| Precision / recall | 93.8% / 85.5% |
| False alarms | 24 of 20,000 genuine payments (0.12%) |
| Fraud rate at night (0-4h) vs day | 19.6% vs 1.3% |

Full query output is saved as CSV files in `results/`.

## Setup and run

Requires Python 3.9+.

```bash
# 1. (optional) create a virtual environment
python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate

# 2. install dependencies
pip install -r requirements.txt

# 3. start the app (fraud.db is built automatically on first run)
uvicorn app:app --reload
```

Open **http://127.0.0.1:8000** for the dashboard.
Interactive API docs (Swagger UI) are at **http://127.0.0.1:8000/docs**.

### Other commands

```bash
python build_db.py          # rebuild fraud.db from scratch
python run_queries.py       # run all SQL queries, save CSVs in results/
python run_queries.py 04    # run only the queries in files starting with 04
pip install -r requirements-dev.txt   # once, for the API tests
python tests.py             # database tests (9)
python tests_api.py         # API tests (6)
```

## API endpoints

| Method | Path | Description |
|--------|------|-------------|
| GET | `/` | Web dashboard |
| GET | `/api/summary` | KPIs, confusion matrix, decisions, rule hits, payments by hour |
| GET | `/api/payments` | Paged payments. Query params: `page`, `decision` (`APPROVE`/`STEP_UP`/`DECLINE`), `q` (customer ID or UPI ID), `missed=1` (missed fraud only) |
| POST | `/api/sql` | Run one read-only `SELECT`/`WITH` query. Body: `{"sql": "SELECT ..."}` |

## Limitations (please read)

- The data is **synthetic** and the fraud patterns were planted by `build_db.py`. The rules were then written to find those patterns, so the 93.8% precision and 85.5% recall show that the rules work on this data. They are **not** a claim about real-world UPI fraud.
- The fraud rate (2.1%) is far higher than real UPI fraud, to give the rules enough cases to evaluate.
- Rule thresholds and risk-score weights (for example 5,000 rupees, 6 senders, 10 minutes) are chosen by hand, not learned from data.
- SQLite stores timestamps as text (`YYYY-MM-DD HH:MM:SS`), so date maths uses `julianday()` and `datetime()`.

## Safety notes

- The app opens `fraud.db` in **read-only mode** (`mode=ro` and `PRAGMA query_only`), so the web page can never change the data.
- The SQL playground accepts a single `SELECT` or `WITH` query, returns at most 200 rows, and stops any query running longer than 3 seconds.


