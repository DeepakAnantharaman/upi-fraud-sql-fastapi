"""tests_api.py: checks the FastAPI endpoints. Run: python tests_api.py   (needs: pip install -r requirements-dev.txt)"""
import unittest

from fastapi.testclient import TestClient

import app as web

client = TestClient(web.app)


class ApiTests(unittest.TestCase):
    def test_home_and_static_files(self):
        self.assertEqual(client.get("/").status_code, 200)
        self.assertEqual(client.get("/static/app.js").status_code, 200)

    def test_summary_numbers_are_consistent(self):
        d = client.get("/api/summary").json()
        cm = d["cm"]
        self.assertEqual(cm["tp"] + cm["fp"] + cm["fn"] + cm["tn"], d["kpi"]["payments"])
        self.assertEqual(cm["tp"] + cm["fn"], d["kpi"]["fraud"])
        self.assertEqual(len(d["hours"]), 24)

    def test_payments_paging_and_filters(self):
        d = client.get("/api/payments?decision=DECLINE").json()
        self.assertLessEqual(len(d["rows"]), 20)
        self.assertTrue(all(r["decision"] == "DECLINE" for r in d["rows"]))
        missed = client.get("/api/payments?missed=1").json()
        self.assertTrue(all(r["is_fraud"] == 1 and r["decision"] == "APPROVE" for r in missed["rows"]))
        self.assertEqual(client.get("/api/payments?page=abc").json()["page"], 1)

    def test_sql_playground_accepts_select(self):
        r = client.post("/api/sql", json={"sql": "SELECT COUNT(*) AS n FROM transactions"})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()["columns"], ["n"])

    def test_sql_playground_rejects_writes_and_multiple_statements(self):
        for bad in ["DROP TABLE customers", "DELETE FROM transactions", "SELECT 1; DROP TABLE customers"]:
            self.assertEqual(client.post("/api/sql", json={"sql": bad}).status_code, 400, bad)

    def test_sql_playground_reports_sql_errors(self):
        r = client.post("/api/sql", json={"sql": "SELECT * FROM no_such_table"})
        self.assertEqual(r.status_code, 400)
        self.assertIn("error", r.json())


if __name__ == "__main__":
    unittest.main(verbosity=2)
