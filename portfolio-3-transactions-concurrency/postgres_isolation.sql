-- EXECUTED on PostgreSQL 16 (Docker) via postgres_isolation_demo.py, which automates these same scenarios with two real connections. Output: evidence/postgres_real_output.txt. You can also run them by hand in two psql sessions.
-- Setup (Portfolio 1 schema adapted to PostgreSQL), then:
CREATE TABLE account (account_id int PRIMARY KEY, balance_kobo bigint NOT NULL CHECK (balance_kobo >= 0));
INSERT INTO account VALUES (1, 100000), (2, 100000);

-- ===== A. Non-repeatable read under READ COMMITTED (PostgreSQL default) =====
-- Session 1:  BEGIN ISOLATION LEVEL READ COMMITTED;  SELECT balance_kobo FROM account WHERE account_id=1;   -- 100000
-- Session 2:  UPDATE account SET balance_kobo = 55 WHERE account_id=1;                                      -- autocommit
-- Session 1:  SELECT balance_kobo FROM account WHERE account_id=1;   -- 55  (value changed inside one txn)  COMMIT;
-- Repeat with REPEATABLE READ: Session 1 keeps seeing 100000 until it commits.

-- ===== B. Lost update prevented with row lock =====
-- Session 1:  BEGIN;  SELECT balance_kobo FROM account WHERE account_id=1 FOR UPDATE;   -- locks the row
-- Session 2:  BEGIN;  SELECT balance_kobo FROM account WHERE account_id=1 FOR UPDATE;   -- BLOCKS
-- Session 1:  UPDATE account SET balance_kobo = balance_kobo - 20000 WHERE account_id=1;  COMMIT;
-- Session 2:  (unblocks, reads 80000)  UPDATE ... - 30000;  COMMIT;                      -- final 50000

-- ===== C. Deadlock, then lock ordering =====
-- Session 1: BEGIN; UPDATE account SET balance_kobo = balance_kobo - 1 WHERE account_id=1;
-- Session 2: BEGIN; UPDATE account SET balance_kobo = balance_kobo - 1 WHERE account_id=2;
-- Session 1: UPDATE account SET balance_kobo = balance_kobo + 1 WHERE account_id=2;   -- waits
-- Session 2: UPDATE account SET balance_kobo = balance_kobo + 1 WHERE account_id=1;   -- ERROR: deadlock detected
-- Fix: every transfer updates the lower account_id first.
