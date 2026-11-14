-- Portfolio 2: business queries for AfriPay. Parameters are literals so the file runs as-is.

-- Q1: Account statement for one account in a date range (very frequent customer query)
-- name: Q1_statement
SELECT txn_id, txn_type, amount_kobo, balance_after_kobo, created_at
FROM txn_ledger
WHERE account_id = 4321 AND created_at BETWEEN '2025-03-01' AND '2025-03-31 23:59:59'
ORDER BY created_at;

-- Q2: Daily transaction volume for a month (ops dashboard)
-- name: Q2_daily_volume
SELECT date(created_at) AS day, COUNT(*) AS txns, SUM(amount_kobo)/100.0 AS naira_total
FROM txn_ledger
WHERE created_at >= '2025-06-01' AND created_at < '2025-07-01'
GROUP BY date(created_at)
ORDER BY day;

-- Q3: Top 10 customers by total deposits (join + aggregate)
-- name: Q3_top_depositors
SELECT c.customer_id, c.full_name, SUM(l.amount_kobo)/100.0 AS deposited_naira
FROM customer c
JOIN account a    ON a.customer_id = c.customer_id
JOIN txn_ledger l ON l.account_id  = a.account_id
WHERE l.txn_type = 'DEPOSIT'
GROUP BY c.customer_id, c.full_name
ORDER BY deposited_naira DESC
LIMIT 10;

-- Q4: Total balance held per branch (join across 3 tables)
-- name: Q4_branch_balances
SELECT b.branch_name, COUNT(DISTINCT c.customer_id) AS customers, SUM(a.balance_kobo)/100.0 AS naira_held
FROM branch b
JOIN customer c ON c.branch_id = b.branch_id
JOIN account a  ON a.customer_id = c.customer_id
GROUP BY b.branch_id, b.branch_name
ORDER BY naira_held DESC;

-- Q5: Look up a customer by email (login / support desk)
-- name: Q5_email_lookup
SELECT customer_id, full_name, phone FROM customer WHERE email = 'c2500@afripay.test';

-- Q6: AUDIT - accounts whose stored balance disagrees with the last ledger entry
--     (should return 0 rows on healthy data). Correlated subquery.
-- name: Q6_audit_balance
SELECT a.account_id, a.balance_kobo AS stored,
       (SELECT balance_after_kobo FROM txn_ledger l
         WHERE l.account_id = a.account_id ORDER BY txn_id DESC LIMIT 1) AS ledger_last
FROM account a
WHERE a.balance_kobo <> COALESCE((SELECT balance_after_kobo FROM txn_ledger l
         WHERE l.account_id = a.account_id ORDER BY txn_id DESC LIMIT 1), 0);

-- Q7: Large withdrawals (fraud screen) in the last quarter
-- name: Q7_large_withdrawals
SELECT account_id, amount_kobo/100.0 AS naira, created_at
FROM txn_ledger
WHERE txn_type = 'WITHDRAWAL' AND amount_kobo > 490000 AND created_at >= '2025-09-01'
ORDER BY amount_kobo DESC
LIMIT 20;
