"""tests.py: checks that the database, constraints, triggers and rules behave as expected. Run: python tests.py"""
import sqlite3
import unittest
from pathlib import Path

import build_db

DB = Path(__file__).parent / "fraud_test.db"


class FraudDbTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        build_db.build(DB)
        cls.con = sqlite3.connect(DB)
        cls.con.execute("PRAGMA foreign_keys = ON")

    @classmethod
    def tearDownClass(cls):
        cls.con.close()
        DB.unlink(missing_ok=True)

    def one(self, sql, *params):
        return self.con.execute(sql, params).fetchone()[0]

    def test_data_loaded(self):
        self.assertEqual(self.one("SELECT COUNT(*) FROM customers"), 1000)
        self.assertGreater(self.one("SELECT COUNT(*) FROM transactions"), 20000)
        self.assertEqual(self.one("SELECT COUNT(*) FROM payees"), 1000)

    def test_no_orphans(self):
        self.assertEqual(self.one("SELECT COUNT(*) FROM transactions t LEFT JOIN customers c ON c.customer_id = t.customer_id WHERE c.customer_id IS NULL"), 0)
        self.assertEqual(self.one("SELECT COUNT(*) FROM transactions t JOIN devices d ON d.device_id = t.device_id WHERE t.txn_ts < d.first_seen"), 0)

    def test_check_constraint_rejects_negative_amount(self):
        with self.assertRaises(sqlite3.IntegrityError):
            self.con.execute("INSERT INTO transactions (txn_ts, customer_id, payee_id, device_id, amount) VALUES ('2026-11-05 10:00:00', 1, 1, 'D0001', -50)")

    def test_foreign_key_rejects_unknown_customer(self):
        with self.assertRaises(sqlite3.IntegrityError):
            self.con.execute("INSERT INTO transactions (txn_ts, customer_id, payee_id, device_id, amount) VALUES ('2026-11-05 10:00:00', 99999, 1, 'D0001', 100)")

    def test_blocked_customer_trigger_and_audit_trigger(self):
        self.con.execute("UPDATE customers SET status = 'blocked' WHERE customer_id = 2")
        self.assertEqual(self.one("SELECT COUNT(*) FROM audit_log WHERE table_name = 'customers' AND record_id = 2 AND new_value = 'blocked'"), 1)
        with self.assertRaises(sqlite3.DatabaseError) as ctx:
            self.con.execute("INSERT INTO transactions (txn_ts, customer_id, payee_id, device_id, amount) VALUES ('2026-11-05 10:00:00', 2, 1, 'D0002', 100)")
        self.assertIn("blocked", str(ctx.exception))
        self.con.rollback()

    def test_blocklist_inserts_are_audited(self):
        self.assertEqual(self.one("SELECT COUNT(*) FROM audit_log WHERE action = 'BLOCKLIST_ADD'"), 5)

    def test_every_payment_gets_one_decision(self):
        self.assertEqual(self.one("SELECT COUNT(*) FROM v_decisions"), self.one("SELECT COUNT(*) FROM transactions"))
        self.assertEqual(self.one("SELECT COUNT(*) FROM v_decisions WHERE decision NOT IN ('APPROVE','STEP_UP','DECLINE')"), 0)

    def test_rules_catch_most_fraud_with_few_false_alarms(self):
        tp, fp, fn = self.con.execute("""SELECT SUM(is_fraud = 1 AND decision <> 'APPROVE'), SUM(is_fraud = 0 AND decision <> 'APPROVE'),
                                                SUM(is_fraud = 1 AND decision = 'APPROVE') FROM v_decisions""").fetchone()
        self.assertGreater(tp / (tp + fn), 0.80, "recall too low")
        self.assertGreater(tp / (tp + fp), 0.80, "precision too low")

    def test_new_device_burst_is_declined_or_stepped_up(self):
        bad = self.one("""SELECT COUNT(*) FROM v_decisions v JOIN transactions t USING (txn_id) JOIN devices d ON d.device_id = t.device_id
                          WHERE d.device_id LIKE 'ATK%' AND v.decision = 'APPROVE'""")
        self.assertEqual(bad, 0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
