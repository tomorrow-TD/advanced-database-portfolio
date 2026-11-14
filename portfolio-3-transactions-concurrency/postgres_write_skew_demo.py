"""Portfolio 3 - write skew: REPEATABLE READ (snapshot isolation) vs SERIALIZABLE on PostgreSQL.
Business rule (cannot be a single-row CHECK): a customer's two accounts may overdraw individually,
but their COMBINED balance must stay >= 0.  Two tellers each withdraw from a different account.
Run: PG_DSN="host=localhost port=55432 user=postgres password=afripay dbname=postgres" python postgres_write_skew_demo.py
"""
import os, threading, pathlib, psycopg
from psycopg import errors
DSN = os.environ.get("PG_DSN", "host=localhost port=55432 user=postgres password=afripay dbname=postgres")
OUT = []
def log(s=""): print(s); OUT.append(s)
def conn(): return psycopg.connect(DSN, autocommit=True)
def reset():
    with conn() as c:
        c.execute("DROP TABLE IF EXISTS joint_acct")
        c.execute("CREATE TABLE joint_acct (account_id int PRIMARY KEY, customer_id int NOT NULL, balance_kobo bigint NOT NULL)")
        c.execute("INSERT INTO joint_acct VALUES (1,7,100000),(2,7,100000)")   # combined 200000

def run(level):
    reset(); res = {}; read_done = [threading.Event(), threading.Event()]
    def teller(n, acct):
        c = conn()
        try:
            c.execute(f"BEGIN ISOLATION LEVEL {level}")
            total = c.execute("SELECT sum(balance_kobo) FROM joint_acct WHERE customer_id=7").fetchone()[0]
            read_done[n].set(); read_done[1 - n].wait(5)          # both read BEFORE either writes
            if total - 150000 >= 0:                                 # rule check on the snapshot it saw
                c.execute("UPDATE joint_acct SET balance_kobo = balance_kobo - 150000 WHERE account_id=%s", (acct,))
            c.execute("COMMIT"); res[n] = f"teller {n+1} withdrew 150000 from account {acct}: COMMITTED (saw combined total {total})"
        except errors.SerializationFailure:
            c.execute("ROLLBACK"); res[n] = f"teller {n+1}: SERIALIZATION FAILURE (SQLSTATE 40001) -> rolled back, must retry"
        finally: c.close()
    ts = [threading.Thread(target=teller, args=(0, 1)), threading.Thread(target=teller, args=(1, 2))]
    [t.start() for t in ts]; [t.join() for t in ts]
    with conn() as c: final = c.execute("SELECT sum(balance_kobo) FROM joint_acct").fetchone()[0]
    log(f"\n== {level} =="); log("  " + res[0]); log("  " + res[1])
    log(f"  final combined balance = {final}  -> " + ("RULE VIOLATED (write skew)" if final < 0 else "rule preserved"))
    return final

with conn() as c: log("Server: " + c.execute("select version()").fetchone()[0][:40])
log("Rule: combined balance of customer 7's two accounts must stay >= 0 (start: 100000 + 100000)")
a = run("REPEATABLE READ"); b = run("SERIALIZABLE")
assert a < 0 and b >= 0, "unexpected outcome"
log("\nRESULT: write skew reproduced under REPEATABLE READ and prevented by SERIALIZABLE (retry needed)")
(pathlib.Path(__file__).parent / "evidence" / "postgres_write_skew_output.txt").write_text("\n".join(OUT) + "\n")
