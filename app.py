"""app.py: FastAPI web app for the UPI fraud SQL project.
Run:  uvicorn app:app --reload   then open http://127.0.0.1:8000   (API docs: http://127.0.0.1:8000/docs)
The app only READS fraud.db (read-only connection). It builds the database on first run."""
import re
import sqlite3
import time
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

import build_db

ROOT = Path(__file__).parent
DB = Path(build_db.DB_PATH).resolve()
app = FastAPI(title="UPI Fraud Detection in SQL", description="Read-only dashboard over a synthetic UPI payments database.")
app.mount("/static", StaticFiles(directory=ROOT / "static"), name="static")
RULES = [("r_new_device", "New phone + big amount"), ("r_night_new_payee", "Night + new receiver + big amount"),
         ("r_velocity", "3+ payments in 10 minutes"), ("r_amount_spike", "Amount 5x usual"),
         ("r_mule_payee", "Mule account (6+ senders)"), ("r_blocklisted", "Blocklisted receiver")]


class SqlQuery(BaseModel):
    sql: str = ""


def connect():
    con = sqlite3.connect(f"{DB.as_uri()}?mode=ro", uri=True)       # read-only: the web page can never change the data
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA query_only = ON")
    return con


@app.get("/", include_in_schema=False)
def home():
    return FileResponse(ROOT / "templates" / "index.html")


@app.get("/api/summary")
def summary():
    con = connect()
    q = lambda sql: [dict(r) for r in con.execute(sql)]
    out = {
        "kpi": q("SELECT COUNT(*) AS payments, SUM(is_fraud) AS fraud, ROUND(SUM(amount), 0) AS value, SUM(decision <> 'APPROVE') AS flagged FROM v_decisions")[0],
        "cm": q("""SELECT SUM(is_fraud = 1 AND decision <> 'APPROVE') AS tp, SUM(is_fraud = 0 AND decision <> 'APPROVE') AS fp,
                          SUM(is_fraud = 1 AND decision = 'APPROVE') AS fn, SUM(is_fraud = 0 AND decision = 'APPROVE') AS tn FROM v_decisions""")[0],
        "decisions": q("""SELECT decision, COUNT(*) AS payments, SUM(is_fraud = 1) AS fraud, SUM(is_fraud = 0) AS genuine FROM v_decisions
                          GROUP BY decision ORDER BY CASE decision WHEN 'DECLINE' THEN 1 WHEN 'STEP_UP' THEN 2 ELSE 3 END"""),
        "rules": [{"rule": label, **q(f"SELECT SUM({col}) AS hits, SUM({col} * is_fraud) AS fraud_hits FROM v_decisions")[0]} for col, label in RULES],
        "hours": q("SELECT hour_of_day AS hour, COUNT(*) AS txns, SUM(is_fraud) AS fraud FROM v_decisions GROUP BY hour_of_day ORDER BY hour_of_day"),
    }
    con.close()
    return out


@app.get("/api/payments")
def payments(page: str = "1", decision: str = "", q: str = "", missed: str = ""):
    try:
        page = max(int(page), 1)
    except ValueError:
        page = 1
    where, params = [], []
    text = q.strip()
    if decision in ("APPROVE", "STEP_UP", "DECLINE"):
        where.append("v.decision = ?"); params.append(decision)
    if text:
        where.append("(CAST(v.customer_id AS TEXT) = ? OR p.upi_id LIKE ?)"); params += [text, f"%{text}%"]
    if missed == "1":
        where.append("v.is_fraud = 1 AND v.decision = 'APPROVE'")
    w = ("WHERE " + " AND ".join(where)) if where else ""
    frm = f"FROM v_decisions v JOIN payees p ON p.payee_id = v.payee_id {w}"
    con = connect()
    total = con.execute(f"SELECT COUNT(*) {frm}", params).fetchone()[0]
    flags = ", ".join(f"v.{c}" for c, _ in RULES)
    rows = con.execute(f"""SELECT v.txn_id, v.txn_ts, v.customer_id, p.upi_id, v.amount, v.risk_score, v.decision, v.is_fraud, {flags}
                           {frm} ORDER BY v.txn_id DESC LIMIT 20 OFFSET ?""", params + [(page - 1) * 20]).fetchall()
    con.close()
    out = []
    for r in rows:
        d = dict(r)
        d["why"] = [label for c, label in RULES if d.pop(c)]
        out.append(d)
    return {"total": total, "page": page, "rows": out}


@app.post("/api/sql")
def run_sql(body: SqlQuery):
    sql = body.sql.strip().rstrip(";").strip()
    if not re.match(r"(?is)^(select|with)\b", sql) or ";" in sql:
        return JSONResponse({"error": "Only a single SELECT or WITH query is allowed."}, status_code=400)
    con = connect()
    deadline = time.time() + 3
    con.set_progress_handler(lambda: time.time() > deadline, 20000)   # stop queries that run longer than 3 seconds
    try:
        cur = con.execute(sql)
        rows = cur.fetchmany(200)
        return {"columns": [d[0] for d in cur.description], "rows": [list(r) for r in rows], "truncated": len(rows) == 200}
    except sqlite3.Error as e:
        return JSONResponse({"error": str(e)}, status_code=400)
    finally:
        con.close()


if not DB.exists():
    print("Building fraud.db (first run only)...")
    build_db.build()

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app:app", reload=True)
