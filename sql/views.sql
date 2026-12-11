-- views.sql: the fraud rules, written as two layered views
-- Layer 1 (v_txn_features): numbers that describe each payment's behaviour, built with window functions
-- Layer 2 (v_decisions)   : rules turn those numbers into a score and an APPROVE / STEP_UP / DECLINE decision

CREATE VIEW v_txn_features AS
SELECT
    t.txn_id, t.txn_ts, t.customer_id, t.payee_id, p.payee_type, t.amount, t.is_fraud,
    CAST(strftime('%H', t.txn_ts) AS INTEGER) AS hour_of_day,

    -- how old is the phone used for this payment, in hours?
    ROUND((julianday(t.txn_ts) - julianday(d.first_seen)) * 24, 2) AS device_age_hours,

    -- velocity: this customer's payments in the last 10 minutes (including this one)
    COUNT(*) OVER (
        PARTITION BY t.customer_id
        ORDER BY julianday(t.txn_ts) * 1440
        RANGE BETWEEN 10 PRECEDING AND CURRENT ROW
    ) AS txns_last_10m,

    -- is this the first time this customer pays this receiver?
    CASE WHEN ROW_NUMBER() OVER (PARTITION BY t.customer_id, t.payee_id ORDER BY t.txn_ts, t.txn_id) = 1
         THEN 1 ELSE 0 END AS first_time_payee,

    -- how big is this payment compared with the customer's average of earlier payments?
    ROUND(t.amount / NULLIF(AVG(t.amount) OVER (
        PARTITION BY t.customer_id ORDER BY t.txn_ts, t.txn_id
        ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING), 0), 2) AS amount_vs_avg,

    -- mule signal: how many different people paid this receiver in the last 7 days?
    -- (the rule below only uses it for person accounts: shops normally have many customers)
    (SELECT COUNT(DISTINCT t2.customer_id)
       FROM transactions t2
      WHERE t2.payee_id = t.payee_id
        AND t2.txn_ts BETWEEN datetime(t.txn_ts, '-7 days') AND t.txn_ts) AS payee_senders_7d
FROM transactions t
JOIN devices d ON d.device_id = t.device_id
JOIN payees  p ON p.payee_id  = t.payee_id;

CREATE VIEW v_decisions AS
WITH flags AS (
    SELECT f.*,
        CASE WHEN f.device_age_hours < 24 AND f.amount >= 5000 THEN 1 ELSE 0 END                         AS r_new_device,
        CASE WHEN f.hour_of_day BETWEEN 0 AND 4 AND f.first_time_payee = 1 AND f.amount >= 5000 THEN 1 ELSE 0 END AS r_night_new_payee,
        CASE WHEN f.txns_last_10m >= 3 THEN 1 ELSE 0 END                                                 AS r_velocity,
        CASE WHEN f.amount_vs_avg >= 5 AND f.amount >= 5000 THEN 1 ELSE 0 END                           AS r_amount_spike,
        CASE WHEN f.payee_type = 'person' AND f.payee_senders_7d >= 6 AND f.first_time_payee = 1 THEN 1 ELSE 0 END                   AS r_mule_payee,
        CASE WHEN b.payee_id IS NOT NULL THEN 1 ELSE 0 END                                               AS r_blocklisted
    FROM v_txn_features f
    LEFT JOIN blocklist b ON b.payee_id = f.payee_id AND b.added_at <= f.txn_ts   -- only blocked from the day it was added
),
scored AS (
    SELECT *, r_new_device * 40 + r_night_new_payee * 30 + r_velocity * 30
              + r_amount_spike * 20 + r_mule_payee * 50 AS risk_score
    FROM flags
)
SELECT *,
       CASE WHEN r_blocklisted = 1 OR risk_score >= 70 THEN 'DECLINE'
            WHEN risk_score >= 40 THEN 'STEP_UP'
            ELSE 'APPROVE' END AS decision
FROM scored;
