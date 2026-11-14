# Portfolio 3 – Transactions and Concurrency (AfriPay Microfinance Bank)

## How it was implemented and tested
`transactions_demo.py` creates a fresh SQLite database (WAL mode) from the Portfolio 1 schema and runs nine scenarios, using **real concurrent connections in separate threads** where concurrency matters. Output: [evidence/transaction_output.txt](evidence/transaction_output.txt). Run: `python transactions_demo.py` (exit code 0 = all scenarios behaved as expected).

| # | Scenario | Observed result | ACID property shown |
|---|---|---|---|
| 1 | Transfer 30,000 kobo, COMMIT | A1 70,000 / A2 130,000, 2 ledger rows, total unchanged | Atomicity, Durability |
| 2 | Simulated crash after debit, before credit → ROLLBACK | Balances and ledger identical to before | Atomicity |
| 3 | Overdraft attempt (999,999 kobo) | `CHECK constraint failed: balance_kobo >= 0`; transfer row also rolled back | Consistency |
| 4 | Reversal of a completed transfer | Compensating ledger rows; balances restored; history kept | Consistency, auditability |
| 5 | **Two clients read-modify-write the same balance** | Expected 50,000, got **80,000** – lost update reproduced | (the problem) |
| 6 | Fix A: `UPDATE … SET balance = balance - x WHERE balance >= x` | 50,000 ✔ | Isolation |
| 7 | Fix B: `BEGIN IMMEDIATE` around read-modify-write, 5 clients | 50,000 ✔ | Isolation (pessimistic lock) |
| 8 | Reader vs uncommitted writer | Reader sees 100,000 (no dirty read); repeatable read inside a transaction | Isolation |
| 9 | 8 threads × 25 transfers + audit | 200 completed, 0 errors, money conserved (200,000), 0 ledger mismatches | All |

## Explanation of the concurrency issue (scenario 5)
Both clients read balance = 100,000. Client 1 writes 100,000 − 20,000 = 80,000; client 2 writes 100,000 − 30,000 = 70,000. The last writer wins, so one withdrawal vanishes (the run above ended at 80,000, but 70,000 is also possible – the point is that it is **not** 50,000). The root cause is computing the new value in the application from a stale read and writing an *absolute* value.

## Control mechanisms demonstrated
1. **Push the arithmetic into one SQL statement** (Fix A). The row is updated under the engine's lock; the `WHERE balance >= x` guard also prevents overdraft. Cheapest and usually best.
2. **Pessimistic locking** (Fix B). `BEGIN IMMEDIATE` takes the write lock first, so competing writers queue and each sees the previous commit. In PostgreSQL the equivalent is `SELECT … FOR UPDATE` (see `postgres_isolation.sql`).
3. **Idempotency key** (`transfer.reference UNIQUE`): a client retrying after a timeout cannot apply the same transfer twice.
4. **Lock ordering** is the standard way to avoid deadlock when a transfer touches two rows (always lock the lower `account_id` first); SQLite sidesteps deadlock by having a single writer.

## Limits of this evidence (stated honestly)
* SQLite offers serialised writers and snapshot reads; it **does not have selectable isolation levels**, so it cannot show a *non-repeatable read*. The PostgreSQL scenarios therefore run separately in [postgres_isolation_demo.py](postgres_isolation_demo.py) (PostgreSQL 16.16 in Docker, two real connections; script version in [postgres_isolation.sql](postgres_isolation.sql)). Output: [evidence/postgres_real_output.txt](evidence/postgres_real_output.txt), image [P3_postgresql_isolation.png](evidence/P3_postgresql_isolation.png).

## PostgreSQL results (real run)
| Scenario | Result |
|---|---|
| A. READ COMMITTED | Session 1 read 100000, then 55 after session 2 committed - **non-repeatable read occurred** |
| A. REPEATABLE READ | Session 1 kept seeing 100000 - snapshot held |
| B. `SELECT ... FOR UPDATE` | Second client blocked ~1.5 s until the first committed, then read 80000; final balance **50000** (no lost update) |
| C. Opposite lock order | PostgreSQL raised **deadlock detected** and aborted one transaction |
| C. Same lock order (lower id first) | Both transactions committed - lock ordering avoids the deadlock |

## Write skew: REPEATABLE READ vs SERIALIZABLE (real run)
[postgres_write_skew_demo.py](postgres_write_skew_demo.py) → [evidence/postgres_write_skew_output.txt](evidence/postgres_write_skew_output.txt), image [P3_write_skew.png](evidence/P3_write_skew.png). Rule: a customer's two accounts (100000 each) may overdraw individually, but their **combined** balance must stay ≥ 0 - a rule no single-row `CHECK` can enforce. Two tellers each read the combined total (200000) and withdraw 150000 from *different* accounts.

| Isolation level | Outcome |
|---|---|
| REPEATABLE READ (snapshot) | Both committed; combined balance **-100000** - write skew, rule violated |
| SERIALIZABLE | One teller got **serialization failure (SQLSTATE 40001)** and must retry; combined balance 50000 - rule preserved |

Lesson: stronger isolation costs retries; the application must be written to retry on 40001. Alternatives are locking both rows (`FOR UPDATE`, ordered by id) or materialising the constraint in one row.
