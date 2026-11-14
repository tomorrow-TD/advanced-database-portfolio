-- Portfolio 2: indexes added after reading the BEFORE execution plans.
CREATE INDEX idx_ledger_account_created ON txn_ledger(account_id, created_at);   -- Q1, Q6 (equality then range, covers ORDER BY)
CREATE INDEX idx_ledger_created          ON txn_ledger(created_at);               -- Q2 range scan
CREATE INDEX idx_ledger_type_created_amt ON txn_ledger(txn_type, created_at, amount_kobo); -- Q7 (equality, range, then filter)
CREATE INDEX idx_account_customer        ON account(customer_id);                 -- Q3, Q4 join
CREATE INDEX idx_customer_branch         ON customer(branch_id);                  -- Q4 join
CREATE INDEX idx_ledger_account_type_amt ON txn_ledger(account_id, txn_type, amount_kobo); -- Q3 covering for the join + filter
CREATE INDEX idx_ledger_account_txn        ON txn_ledger(account_id, txn_id);                      -- Q6 latest entry per account without sorting
-- Q5: customer.email already has an automatic unique index from the UNIQUE constraint in schema.sql.
ANALYZE;
