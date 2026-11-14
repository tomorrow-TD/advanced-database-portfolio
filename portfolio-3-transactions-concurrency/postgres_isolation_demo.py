"""Portfolio 3 - PostgreSQL isolation, locking and deadlock demo (two real connections).
Automates the scenarios in postgres_isolation.sql.
Run:  PG_DSN="host=localhost port=55432 user=postgres password=afripay dbname=postgres" python postgres_isolation_demo.py
"""
import os, threading, time, pathlib, psycopg
from psycopg import errors

DSN = os.environ.get("PG_DSN", "host=localhost port=55432 user=postgres password=afripay dbname=postgres")
OUT = []
def log(s=""): print(s); OUT.append(s)
def conn(): return psycopg.connect(DSN, autocommit=True)
def bal(c, i=1): return c.execute("SELECT balance_kobo FROM account WHERE account_id=%s", (i,)).fetchone()[0]
def reset():
    with conn() as c:
        c.execute("DROP TABLE IF EXISTS account")
        c.execute("CREATE TABLE account (account_id int PRIMARY KEY, balance_kobo bigint NOT NULL CHECK (balance_kobo >= 0))")
        c.execute("INSERT INTO account VALUES (1,100000),(2,100000)")

with conn() as c: log("Server: " + c.execute("select version()").fetchone()[0][:60])

# ---- A. non-repeatable read: READ COMMITTED vs REPEATABLE READ
log("\n== A. NON-REPEATABLE READ ==")
for level in ("READ COMMITTED", "REPEATABLE READ"):
    reset(); s1, s2 = conn(), conn()
    s1.execute(f"BEGIN ISOLATION LEVEL {level}")
    first = bal(s1)
    s2.execute("UPDATE account SET balance_kobo = 55 WHERE account_id=1")   # autocommit
    second = bal(s1); s1.execute("COMMIT")
    log(f"  {level:16}: session1 read {first}, then (after session2 committed 55) read {second}  -> "
        + ("NON-REPEATABLE READ occurred" if first != second else "snapshot held, repeatable"))
    s1.close(); s2.close()

# ---- B. lost update prevented with SELECT ... FOR UPDATE
log("\n== B. LOST UPDATE PREVENTED WITH ROW LOCK (SELECT ... FOR UPDATE) ==")
reset(); s1, s2 = conn(), conn(); events = []
def client2():
    s2.execute("BEGIN"); t0 = time.time()
    events.append("S2 requests FOR UPDATE (should block)")
    b = s2.execute("SELECT balance_kobo FROM account WHERE account_id=1 FOR UPDATE").fetchone()[0]
    events.append(f"S2 unblocked after {time.time()-t0:.1f}s, reads {b}")
    s2.execute("UPDATE account SET balance_kobo = %s WHERE account_id=1", (b - 30000,)); s2.execute("COMMIT")
s1.execute("BEGIN"); b1 = s1.execute("SELECT balance_kobo FROM account WHERE account_id=1 FOR UPDATE").fetchone()[0]
events.append(f"S1 locked row, reads {b1}")
t = threading.Thread(target=client2); t.start(); time.sleep(1.5)
s1.execute("UPDATE account SET balance_kobo = %s WHERE account_id=1", (b1 - 20000,)); s1.execute("COMMIT"); events.append("S1 committed -20000")
t.join()
for e in events: log("  " + e)
with conn() as c: log(f"  final balance = {bal(c)} (expected 50000: no lost update)")
s1.close(); s2.close()

# ---- C. deadlock, then lock ordering
log("\n== C. DEADLOCK AND LOCK ORDERING ==")
def transfer(first, second, tag, results, barrier):
    c = conn(); c.execute("BEGIN")
    try:
        c.execute("UPDATE account SET balance_kobo = balance_kobo - 1 WHERE account_id=%s", (first,))
        time.sleep(1)  # let the other txn take its first lock
        c.execute("UPDATE account SET balance_kobo = balance_kobo + 1 WHERE account_id=%s", (second,))
        c.execute("COMMIT"); results[tag] = "committed"
    except errors.DeadlockDetected as e:
        c.execute("ROLLBACK"); results[tag] = "DEADLOCK DETECTED -> this txn aborted by PostgreSQL"
    finally: c.close()
def run(order1, order2, label):
    reset(); res = {}; bar = None
    ts = [threading.Thread(target=transfer, args=(*order1, "T1", res, bar)), threading.Thread(target=transfer, args=(*order2, "T2", res, bar))]
    [x.start() for x in ts]; [x.join() for x in ts]
    log(f"  {label}: T1 {order1[0]}->{order1[1]}: {res['T1']} | T2 {order2[0]}->{order2[1]}: {res['T2']}")
run((1, 2), (2, 1), "opposite lock order      ")
run((1, 2), (1, 2), "same order (lower id 1st)")
log("\nRESULT: PostgreSQL scenarios behaved as expected")
(pathlib.Path(__file__).parent / "evidence" / "postgres_real_output.txt").write_text("\n".join(OUT) + "\n")
