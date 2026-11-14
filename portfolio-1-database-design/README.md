# Portfolio 1 – Database Design and Modelling

## 1. Selected case study

| Item | Statement |
|---|---|
| **Organisation / scenario** | **AfriPay Microfinance Bank** – a *simulated* retail bank / fintech platform (no real customer data) |
| **Nature of the system** | Retail banking: customer onboarding, savings/current accounts, deposits, withdrawals, inter-account transfers, reversals and auditing |
| **Users of the database** | Customers (mobile app), tellers/branch staff, operations/reconciliation team, auditors, and the transfer-processing service |
| **Major data stored** | Branches, customers, accounts, transfers, ledger entries (transactions), audit log |
| **Key operations supported** | Open account; deposit; withdraw; transfer funds; reverse a failed transfer; audit/reconcile balances; produce statements |

This same case study is used in Portfolios 2–5.

## 2. ER diagram

Rendered automatically by GitHub (Mermaid).

```mermaid
erDiagram
    BRANCH   ||--o{ CUSTOMER   : "registers"
    CUSTOMER ||--o{ ACCOUNT    : "owns"
    ACCOUNT  ||--o{ TRANSFER   : "sends (from)"
    ACCOUNT  ||--o{ TRANSFER   : "receives (to)"
    ACCOUNT  ||--o{ TXN_LEDGER : "has entries"
    TRANSFER |o--o{ TXN_LEDGER : "produces 2 entries"
    ACCOUNT  ||--o{ AUDIT_LOG  : "is audited by"

    BRANCH   { int branch_id PK  string branch_name UK  string city  string state }
    CUSTOMER { int customer_id PK  string full_name  string email UK  string phone UK  string bvn UK  int branch_id FK  text created_at }
    ACCOUNT  { int account_id PK  string account_number UK  int customer_id FK  string account_type  int balance_kobo  string status  text opened_at }
    TRANSFER { int transfer_id PK  int from_account_id FK  int to_account_id FK  int amount_kobo  string status  string reference UK  text created_at }
    TXN_LEDGER { int txn_id PK  int account_id FK  int transfer_id FK  string txn_type  int amount_kobo  int balance_after_kobo  text created_at }
    AUDIT_LOG { int audit_id PK  int account_id FK  string event  string detail  text logged_at }
```

## 3. Relational schema

Full DDL: [schema.sql](schema.sql). Summary:

```
branch(branch_id PK, branch_name UK, city, state)
customer(customer_id PK, full_name, email UK, phone UK, bvn UK, branch_id FK→branch, created_at)
account(account_id PK, account_number UK, customer_id FK→customer, account_type, balance_kobo, status, opened_at)
transfer(transfer_id PK, from_account_id FK→account, to_account_id FK→account, amount_kobo, status, reference UK, created_at)
txn_ledger(txn_id PK, account_id FK→account, transfer_id FK→transfer NULLABLE, txn_type, amount_kobo, balance_after_kobo, created_at)
audit_log(audit_id PK, account_id FK→account, event, detail, logged_at)
```

## 4. Keys and constraints (and why)

| Constraint | Purpose |
|---|---|
| PK on every table | Entity integrity |
| FKs (`customer.branch_id`, `account.customer_id`, `transfer.*_account_id`, `txn_ledger.*`) | Referential integrity; `PRAGMA foreign_keys=ON` enforces them |
| `UNIQUE` on email, phone, BVN, account_number, transfer.reference | Prevents duplicate customers/accounts; `reference` is an **idempotency key** so a retried transfer cannot be applied twice |
| `CHECK (balance_kobo >= 0)` | The database itself prevents overdrafts even if application code has a bug |
| `CHECK (amount_kobo > 0)`, `CHECK (from_account_id <> to_account_id)` | Rejects zero/negative amounts and self-transfers |
| `CHECK (account_type/status/txn_type IN (...))` | Domain integrity (enumerated values) |
| Money as integer **kobo** | Avoids floating-point rounding errors in financial data |

## 5. Normalisation explanation

* **1NF** – All attributes are atomic; no repeating groups (a customer's several accounts are rows in `account`, not columns like `account1, account2`).
* **2NF** – Every table has a single-column surrogate key, so no partial dependencies are possible.
* **3NF** – No transitive dependencies. Example: branch city/state depend on `branch_id`, not on the customer, so they live in `branch`; storing `city` in `customer` would make `customer_id → branch_id → city` a transitive dependency and cause update anomalies.
* **BCNF** – Every non-trivial determinant is a candidate key (e.g. `email`, `bvn`, `account_number` are candidate keys of their tables and also unique).
* **Controlled denormalisation:** `txn_ledger.balance_after_kobo` and `account.balance_kobo` are *derivable* from the ledger. They are kept deliberately for read performance and for audit (a running balance on each statement line). Consistency is protected by updating both inside one transaction (Portfolio 3) and verified by a reconciliation query (Portfolio 2, Q6).

## 6. How this was built and tested

`python build_db.py` runs `schema.sql` against a fresh SQLite database and prints each table's columns, FKs and a constraint test (inserting an invalid row for each rule and confirming it is rejected). Output is saved in [evidence/constraint_tests.txt](evidence/constraint_tests.txt).
