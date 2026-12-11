-- 03_fraud_patterns.sql: finding the two fraud patterns with plain SQL (no rules yet)

-- name: mule_candidates
-- A mule account receives money from many different people
SELECT p.upi_id, COUNT(DISTINCT t.customer_id) AS distinct_senders, COUNT(*) AS txns, ROUND(SUM(t.amount), 0) AS total_received,
       ROUND(100.0 * SUM(t.is_fraud) / COUNT(*), 1) AS fraud_share_pct
FROM transactions t JOIN payees p ON p.payee_id = t.payee_id
WHERE p.payee_type = 'person'
GROUP BY p.payee_id HAVING COUNT(DISTINCT t.customer_id) >= 8
ORDER BY distinct_senders DESC;

-- name: account_takeover_sessions
-- Customers who suddenly pay from a second phone, and what that phone did
SELECT t.customer_id, d.device_id, d.first_seen, COUNT(*) AS txns, ROUND(SUM(t.amount), 0) AS total_amount,
       ROUND((julianday(MAX(t.txn_ts)) - julianday(MIN(t.txn_ts))) * 1440, 0) AS minutes_active, SUM(t.is_fraud) AS fraud_txns
FROM transactions t JOIN devices d ON d.device_id = t.device_id
WHERE d.first_seen > (SELECT MIN(x.first_seen) FROM devices x WHERE x.customer_id = d.customer_id)
GROUP BY t.customer_id, d.device_id
ORDER BY total_amount DESC LIMIT 10;

-- name: night_vs_day
SELECT CASE WHEN CAST(strftime('%H', txn_ts) AS INTEGER) BETWEEN 0 AND 4 THEN 'night (0-4)' ELSE 'day (5-23)' END AS period,
       COUNT(*) AS txns, SUM(is_fraud) AS fraud_txns, ROUND(100.0 * SUM(is_fraud) / COUNT(*), 2) AS fraud_rate_pct
FROM transactions GROUP BY period;

-- name: amount_bands
SELECT CASE WHEN amount < 1000 THEN 'a. under 1,000' WHEN amount < 5000 THEN 'b. 1,000 to 4,999'
            WHEN amount < 10000 THEN 'c. 5,000 to 9,999' ELSE 'd. 10,000 and above' END AS band,
       COUNT(*) AS txns, SUM(is_fraud) AS fraud_txns, ROUND(100.0 * SUM(is_fraud) / COUNT(*), 2) AS fraud_rate_pct
FROM transactions GROUP BY band ORDER BY band;
