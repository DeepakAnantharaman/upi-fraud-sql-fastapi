-- 01_data_quality.sql: check the data before trusting any number built on it

-- name: row_counts
SELECT 'customers' AS table_name, COUNT(*) AS row_count FROM customers
UNION ALL SELECT 'devices', COUNT(*) FROM devices
UNION ALL SELECT 'payees', COUNT(*) FROM payees
UNION ALL SELECT 'transactions', COUNT(*) FROM transactions
UNION ALL SELECT 'blocklist', COUNT(*) FROM blocklist
UNION ALL SELECT 'audit_log', COUNT(*) FROM audit_log;

-- name: orphan_check
-- Every payment must point to a real customer, payee and device. Expect 0 for each.
SELECT SUM(c.customer_id IS NULL) AS missing_customer,
       SUM(p.payee_id IS NULL)    AS missing_payee,
       SUM(d.device_id IS NULL)   AS missing_device
FROM transactions t
LEFT JOIN customers c ON c.customer_id = t.customer_id
LEFT JOIN payees p    ON p.payee_id    = t.payee_id
LEFT JOIN devices d   ON d.device_id   = t.device_id;

-- name: duplicate_check
-- The same customer, payee, time and amount twice would be suspicious. Expect no rows.
SELECT customer_id, payee_id, txn_ts, amount, COUNT(*) AS copies
FROM transactions
GROUP BY customer_id, payee_id, txn_ts, amount
HAVING COUNT(*) > 1;

-- name: amount_profile
SELECT COUNT(*) AS txns, MIN(amount) AS smallest, ROUND(AVG(amount), 2) AS average, MAX(amount) AS largest,
       MIN(txn_ts) AS first_payment, MAX(txn_ts) AS last_payment
FROM transactions;

-- name: payments_before_device_existed
-- A payment cannot use a phone before that phone was first seen. Expect 0.
SELECT COUNT(*) AS bad_rows
FROM transactions t JOIN devices d ON d.device_id = t.device_id
WHERE t.txn_ts < d.first_seen;
