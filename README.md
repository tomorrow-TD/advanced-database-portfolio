# MIT 8103 Advanced Database Systems – Practical Portfolio

**Student:** Hamzat Abdul-Basit · **Student ID:** 301930951
**Case study:** AfriPay Microfinance Bank – a *simulated* retail bank / fintech platform (customers, accounts, transfers, ledger, audit). Used consistently in all five portfolios.

| Portfolio | Folder | What to look at | How to run |
|---|---|---|---|
| 1 Design & Modelling | [portfolio-1-database-design](portfolio-1-database-design) | ER diagram, `schema.sql`, normalisation, constraint tests | `python build_db.py` |
| 2 Query Optimisation | [portfolio-2-query-optimisation](portfolio-2-query-optimisation) | 7 queries, before/after execution plans, indexes | `python benchmark.py` |
| 3 Transactions & Concurrency | [portfolio-3-transactions-concurrency](portfolio-3-transactions-concurrency) | commit, rollback, lost update + fixes, isolation | `python transactions_demo.py` |
| 4 NoSQL | [portfolio-4-nosql](portfolio-4-nosql) | MongoDB document model | `python mongo_demo.py` |
| 5 Distributed & Cloud | [portfolio-5-distributed-cloud](portfolio-5-distributed-cloud) | sharding, replication, failover simulation + design | `python shard_replica_sim.py` |

Requirements: Python 3.10+. Portfolios 1-3 (SQLite) and the Portfolio 5 simulation use only the standard library. Real-server runs need Docker plus `pip install pymongo "psycopg[binary]"`; the emulator fallback needs `pip install mongomock`; `tools/render_evidence.py` needs `pip install pillow`.

## Evidence status
| Item | Status |
|---|---|
| Portfolios 1-3 (SQLite) | Executed; outputs in each `evidence/` folder |
| Portfolio 3 PostgreSQL isolation | **Executed** on PostgreSQL 16 (Docker): `postgres_isolation_demo.py` |
| Portfolio 4 | **Executed** on a real MongoDB 7 replica set (Docker): `mongo_demo.py` and `mongosh_script.js`; earlier mongomock run kept for comparison |
| Portfolio 5 | Simulation executed; `docker-compose.yml` **executed** (3-node replica set, election and failover shown) |
| Portfolio 3 write skew | **Executed**: REPEATABLE READ violated the rule, SERIALIZABLE prevented it (`postgres_write_skew_demo.py`) |
| Portfolio 5 sharded cluster | **Executed**: real mongos + config server + 2 shard replica sets (`docker-compose.sharded.yml`) |
| Not done | Cloud-provider / multi-machine deployment (needs a cloud account); 3-member config replica set |
| Images in `evidence/*.png` | **Rendered from the real output files** by `tools/render_evidence.py` (not live screen captures); ER diagram drawn from `schema.sql` |

## AI-use declaration
* **Tool:** Claude (Anthropic) via Claude Code.
* **Used for:** drafting the schema, Python/SQL/mongosh scripts, the evidence-rendering tool, README and documentation text, and a first draft of the reflection, from the assignment brief.
* **Verification:** every script was executed and its real output saved. Real-server work ran in Docker (PostgreSQL 16, MongoDB 7 three-node replica set). Faults found and fixed along the way: a query threshold that returned no rows, an index that still needed a sort, a PostgreSQL script that hung on its own synchronisation, and placeholder account numbers in the mongosh script. Images in `evidence/*.png` are rendered from the saved output files, not live screen captures. I reviewed the code and can explain it if selected for verification.

## References
SQLite documentation (sqlite.org, "EXPLAIN QUERY PLAN", "Write-Ahead Logging"); MongoDB Manual (data modelling, sharding, replica sets); PostgreSQL docs (transaction isolation); Kleppmann, M. (2017) *Designing Data-Intensive Applications*, O'Reilly.
