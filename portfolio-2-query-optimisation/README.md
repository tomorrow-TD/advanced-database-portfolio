# Portfolio 2 – Query Processing and Optimisation (AfriPay Microfinance Bank)

## How it was implemented and tested
1. `seed.py` builds the Portfolio 1 schema and loads a **reproducible** dataset (random seed 42): 8 branches, 5,000 customers, 7,500 accounts, **200,000 ledger rows**.
2. `queries.sql` holds 7 business queries (statement, daily volume, top depositors, branch balances, email lookup, balance audit, fraud screen).
3. `benchmark.py` runs every query **before** adding indexes, captures `EXPLAIN QUERY PLAN` and the median of 5 timed runs, applies `indexes.sql`, then repeats.
4. Raw output: [evidence/execution_plans_and_timings.txt](evidence/execution_plans_and_timings.txt).

Run it: `python benchmark.py` (Python 3, no packages needed). Engine: SQLite 3.45. Timings are from one laptop, so treat them as *relative* evidence, not absolute figures.

## Results (median ms, 5 runs; saved in evidence/execution_plans_and_timings.txt)

Absolute timings change slightly on every run; the plans and the order of magnitude do not.

| Query | Purpose | Before | After | Speed-up |
|---|---|---:|---:|---:|
| Q1 | Statement for one account + date range | 20.29 | 0.09 | 221× |
| Q2 | Daily volume for a month | 24.85 | 6.39 | 3.9× |
| Q3 | Top 10 depositors (3-table join + aggregate) | 124.85 | 18.74 | 6.7× |
| Q4 | Balance per branch (3-table join) | 7.47 | 2.53 | 2.9× |
| Q5 | Customer lookup by email | 0.09 | 0.03 | 2.6× |
| Q6 | Audit: stored balance vs ledger | 1781.23 | 7.89 | 226× |
| Q7 | Large withdrawals fraud screen | 15.13 | 1.05 | 14.4× |

## Execution-plan analysis
* **Q1** – Before: `SCAN txn_ledger` (reads all 200k rows) + temp B-tree sort. After: `SEARCH ... USING INDEX idx_ledger_account_created (account_id=? AND created_at>? AND created_at<?)`. A composite index with the **equality column first, range column second** both seeks and returns rows already ordered, so the sort disappears.
* **Q2** – The range filter on `created_at` is served by a covering index (the planner chose `idx_ledger_type_created_amt`, which also contains `amount_kobo`), so the table is never touched. A temp B-tree remains for `GROUP BY date(created_at)` because grouping on a *function* of the column cannot use index order – a possible further fix is storing a `created_date` column.
* **Q3** – Before, the planner scanned the whole ledger and probed `account`/`customer` by primary key per row. After, it scans the 5,000 customers and uses covering indexes on `account(customer_id)` and `txn_ledger(account_id, txn_type, amount_kobo)`, so the join and the `SUM` read only index pages.
* **Q4** – Plan unchanged in substance, so no real gain (the 2.9× shown is run-to-run noise on a ~3-7 ms query; an earlier run measured 3.49 → 3.53 ms). The planner already started from `account` and used primary-key lookups into 8 branches and 5,000 customers; the data touched is small. **Lesson:** an index is not automatically useful, and every index adds write cost, so I kept only indexes whose plans changed for the better. (`idx_customer_branch` is retained for the join direction the planner picked after `ANALYZE` but is the weakest justified index; I would drop it in production if write cost mattered.)
* **Q5** – Already optimal (sub-0.1 ms either way): the `UNIQUE(email)` constraint creates an index, so no extra index is required.
* **Q6** – The correlated subquery ran `SCAN l` once per account (7,500 full scans of 200k rows – quadratic behaviour). The first index attempt still needed a temp sort; adding `(account_id, txn_id)` lets "latest entry per account" be an index seek, giving **226×**.
* **Q7** – Equality on `txn_type`, range on `created_at`, then the `amount_kobo` filter inside the same index. The temp sort remains but only over matching rows.

## Trade-offs
Indexes speed reads but slow every `INSERT` into `txn_ledger` (the hottest table in a bank) and use disk. The six ledger/lookup indexes are justified by the measured read gains; a real deployment should re-measure insert throughput and consider partitioning the ledger by month.
