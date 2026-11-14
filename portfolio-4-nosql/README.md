# Portfolio 4 – NoSQL and Advanced Data Models (AfriPay Microfinance Bank)

## Chosen model: document store (MongoDB), with a key-value supporting role
Same case study as Portfolios 1–3. This is a **complement** to the relational ledger, not a replacement: money movement stays in the ACID relational core; the document store serves read-heavy, flexible-shape workloads.

| Collection | Design | Reason |
|---|---|---|
| `customers` | Accounts **embedded** as an array; optional `business` sub-document; `kyc` sub-document | Read together (one query returns customer + accounts), bounded size (a customer has few accounts), updated atomically (single-document atomicity) |
| `transactions` | **Referenced** by `account_number` / `customer_id`; optional `counterparty` for transfers | Unbounded growth – embedding would hit the 16 MB document limit and make every write rewrite a huge document |
| `notifications` | One collection, **different shapes** (SMS, PUSH, EMAIL carry different fields) | In SQL this needs sparse nullable columns or several tables |

Key-value suggestion (design only, not implemented): Redis for **idempotency keys** (`SET transfer:ref NX EX 86400`) and cached balances/session tokens, because they need sub-millisecond lookups by a single key.

## Implementation evidence
* [mongo_demo.py](mongo_demo.py) – loads 200 customers, 5,000 transactions, 3 notifications; creates indexes; runs 6 operations (embedded read, indexed latest-transactions query, `$group` aggregation, schema-flexibility query, atomic `$inc` on an embedded balance, mixed-shape notifications) and asserts the results.
* Output: [evidence/mongo_output.txt](evidence/mongo_output.txt). The first line states the backend.
* [mongosh_script.js](mongosh_script.js) – index creation, `$jsonSchema` validation, `explain("executionStats")`, and a multi-document transaction for a real server.

> **What was run.** `mongo_demo.py` was executed against a **real MongoDB 7 server** (Docker, 3-node replica set; see [evidence/mongo_output.txt](evidence/mongo_output.txt), first line states the backend) and `mongosh_script.js` was executed with mongosh ([evidence/mongosh_real_output.txt](evidence/mongosh_real_output.txt)): the plan for the latest-transactions query was an **IXSCAN** (3 keys / 3 docs examined, no collection scan); a multi-document transaction **committed** (1000 kobo moved between two embedded accounts) and an overdrawing transaction **rolled back** leaving balances unchanged. An earlier run on the `mongomock` emulator is kept in [evidence/mongo_output_mongomock.txt](evidence/mongo_output_mongomock.txt) for comparison. Run it yourself: `MONGO_URI="mongodb://localhost:27017/?directConnection=true" python mongo_demo.py` (needs `pip install pymongo`).

## Suitability: document vs relational for this system
| Concern | Relational (Portfolios 1–3) | Document (this portfolio) |
|---|---|---|
| Money transfers, strict consistency, auditing | **Best fit** – multi-row ACID, CHECK/FK constraints | Possible (multi-document transactions) but constraints are weaker |
| Customer profile / KYC with varying fields | Many nullable columns or EAV tables | **Natural fit** – flexible sub-documents |
| Notifications / event payloads of varying shape | Awkward | **Natural fit** |
| Ad-hoc financial reporting with joins | **Best fit** | Needs `$lookup`/denormalisation |
| Horizontal scale of huge, append-only history | Harder (needs manual partitioning) | Built-in sharding (Portfolio 5) |

Conclusion: **polyglot persistence** – relational for the ledger of record; MongoDB for profile, notification and activity-feed data; Redis for idempotency/caching.

## Trade-offs encountered
Embedding accounts makes the profile read one query but means cross-customer reports and a transfer between two customers touch two documents, which needs a multi-document transaction. That is why the ledger is not stored here.
