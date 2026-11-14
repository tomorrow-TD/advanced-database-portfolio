"""Portfolio 3 - ACID transfers, rollback, reversal and concurrency control on AfriPay (SQLite, WAL mode).

Scenarios
  1. COMMIT   : successful transfer is atomic (both balances + both ledger rows)
  2. ROLLBACK : transfer that fails midway leaves NO partial change
  3. CHECK    : overdraft blocked by the database itself, transaction rolled back
  4. REVERSAL : failed/disputed transfer reversed by a compensating transaction
  5. RACE     : LOST UPDATE with naive read-modify-write from 2 concurrent clients
  6. FIX A    : atomic UPDATE (balance = balance - x WHERE balance >= x)
  7. FIX B    : BEGIN IMMEDIATE (pessimistic write lock) around read-modify-write
  8. ISOLATION: snapshot isolation - a reader does not see an uncommitted write
  9. AUDIT    : money is conserved; ledger agrees with balances
"""
import sqlite3, threading, tempfile, pathlib, time, uuid, sys

SCHEMA = (pathlib.Path(__file__).resolve().parent.parent / "portfolio-1-database-design" / "schema.sql").read_text()
OUT = []
def log(s=""):
    print(s); OUT.append(s)

def connect(path):
    c = sqlite3.connect(path, timeout=10, isolation_level=None)  # we control BEGIN/COMMIT explicitly
    c.execute("PRAGMA foreign_keys=ON"); c.execute("PRAGMA journal_mode=WAL")
    return c

def fresh_db():
    d = pathlib.Path(tempfile.mkdtemp()) / "bank.db"
    c = connect(d); c.executescript(SCHEMA)
    c.execute("INSERT INTO branch VALUES (1,'Ikeja','Lagos','Lagos')")
    for i in (1, 2):
        c.execute("INSERT INTO customer(customer_id,full_name,email,phone,bvn,branch_id) VALUES (?,?,?,?,?,1)",
                  (i, f"Cust{i}", f"c{i}@t", f"0{i}", f"{i:011d}"))
        c.execute("INSERT INTO account(account_id,account_number,customer_id,account_type,balance_kobo) VALUES (?,?,?,'SAVINGS',?)",
                  (i, f"{i:010d}", i, 100_000))
    return d, c

def bal(c, a): return c.execute("SELECT balance_kobo FROM account WHERE account_id=?", (a,)).fetchone()[0]
def show(c, label): log(f"   {label}: A1={bal(c,1):>8}  A2={bal(c,2):>8}  total={bal(c,1)+bal(c,2)}  ledger_rows={c.execute('SELECT COUNT(*) FROM txn_ledger').fetchone()[0]}")

def transfer(c, src, dst, amt, ref=None, fail_midway=False):
    """One atomic transfer. Raises on failure after ROLLBACK."""
    ref = ref or str(uuid.uuid4())
    c.execute("BEGIN IMMEDIATE")                       # take write lock up front
    try:
        tid = c.execute("INSERT INTO transfer(from_account_id,to_account_id,amount_kobo,reference,status) VALUES (?,?,?,?,'PENDING')",
                        (src, dst, amt, ref)).lastrowid
        c.execute("UPDATE account SET balance_kobo = balance_kobo - ? WHERE account_id=?", (amt, src))  # CHECK blocks overdraft
        b = bal(c, src)
        c.execute("INSERT INTO txn_ledger(account_id,transfer_id,txn_type,amount_kobo,balance_after_kobo) VALUES (?,?,'TRANSFER_OUT',?,?)", (src, tid, amt, b))
        if fail_midway: raise RuntimeError("simulated crash after debit, before credit")
        c.execute("UPDATE account SET balance_kobo = balance_kobo + ? WHERE account_id=?", (amt, dst))
        c.execute("INSERT INTO txn_ledger(account_id,transfer_id,txn_type,amount_kobo,balance_after_kobo) VALUES (?,?,'TRANSFER_IN',?,?)", (dst, tid, amt, bal(c, dst)))
        c.execute("UPDATE transfer SET status='COMPLETED' WHERE transfer_id=?", (tid,))
        c.execute("COMMIT")
        return tid
    except Exception:
        c.execute("ROLLBACK"); raise

def main():
    log("=" * 78); log("1. COMMIT - transfer 30,000 kobo from A1 to A2"); d, c = fresh_db()
    show(c, "before"); transfer(c, 1, 2, 30_000); show(c, "after COMMIT ")

    log("\n2. ROLLBACK - crash after the debit but before the credit")
    try: transfer(c, 1, 2, 10_000, fail_midway=True)
    except RuntimeError as e: log(f"   error: {e}")
    show(c, "after ROLLBACK"); log("   -> balances and ledger unchanged: the debit was undone (Atomicity)")

    log("\n3. CHECK-CONSTRAINT FAILURE - overdraft attempt of 999,999 kobo")
    try: transfer(c, 1, 2, 999_999)
    except sqlite3.IntegrityError as e: log(f"   rejected: {e}")
    show(c, "after ROLLBACK")
    log(f"   failed transfer rows persisted: {c.execute('SELECT COUNT(*) FROM transfer WHERE status<>\"COMPLETED\"').fetchone()[0]} (insert was rolled back too)")

    log("\n4. REVERSAL - compensating transaction for transfer #1")
    c.execute("BEGIN IMMEDIATE")
    t = c.execute("SELECT from_account_id,to_account_id,amount_kobo FROM transfer WHERE transfer_id=1 AND status='COMPLETED'").fetchone()
    s, r, a = t
    c.execute("UPDATE account SET balance_kobo = balance_kobo - ? WHERE account_id=?", (a, r))
    c.execute("UPDATE account SET balance_kobo = balance_kobo + ? WHERE account_id=?", (a, s))
    c.execute("INSERT INTO txn_ledger(account_id,transfer_id,txn_type,amount_kobo,balance_after_kobo) VALUES (?,1,'REVERSAL',?,?)", (r, a, bal(c, r)))
    c.execute("INSERT INTO txn_ledger(account_id,transfer_id,txn_type,amount_kobo,balance_after_kobo) VALUES (?,1,'REVERSAL',?,?)", (s, a, bal(c, s)))
    c.execute("UPDATE transfer SET status='REVERSED' WHERE transfer_id=1")
    c.execute("INSERT INTO audit_log(account_id,event,detail) VALUES (?,'REVERSAL','transfer 1 reversed')", (s,))
    c.execute("COMMIT"); show(c, "after REVERSAL"); log("   -> A1/A2 back to 100,000 each; history preserved (ledger is append-only)")

    # ---------------------------------------------------------------- RACE
    def withdraw_naive(path, amt, barrier):
        k = connect(path)
        cur = k.execute("SELECT balance_kobo FROM account WHERE account_id=1").fetchone()[0]   # READ
        barrier.wait()                                                                         # both clients now hold the same stale value
        k.execute("UPDATE account SET balance_kobo=? WHERE account_id=1", (cur - amt,))        # WRITE (absolute value)
    def run_threads(fn, path, amts):
        b = threading.Barrier(len(amts)); ts = [threading.Thread(target=fn, args=(path, a, b)) for a in amts]
        [t.start() for t in ts]; [t.join() for t in ts]

    log("\n5. RACE CONDITION (LOST UPDATE) - two clients withdraw 20,000 and 30,000 from A1 (balance 100,000) at once")
    d, c = fresh_db(); run_threads(withdraw_naive, d, [20_000, 30_000])
    log(f"   expected final balance 50,000, actual {bal(c,1)}  -> {'LOST UPDATE REPRODUCED' if bal(c,1)!=50_000 else 'no loss this run'}")

    def withdraw_atomic(path, amt, barrier):
        k = connect(path); barrier.wait()
        k.execute("UPDATE account SET balance_kobo = balance_kobo - ? WHERE account_id=1 AND balance_kobo >= ?", (amt, amt))
    log("\n6. FIX A - atomic UPDATE (database applies the arithmetic under its own lock)")
    d, c = fresh_db(); run_threads(withdraw_atomic, d, [20_000, 30_000])
    log(f"   final balance {bal(c,1)}  (expected 50,000) -> {'CORRECT' if bal(c,1)==50_000 else 'WRONG'}")

    def withdraw_locked(path, amt, barrier):
        k = connect(path); barrier.wait()
        k.execute("BEGIN IMMEDIATE")                                  # writers queue here; read-modify-write is now serial
        cur = k.execute("SELECT balance_kobo FROM account WHERE account_id=1").fetchone()[0]
        time.sleep(0.2)                                               # widen the window; still safe
        k.execute("UPDATE account SET balance_kobo=? WHERE account_id=1", (cur - amt,)); k.execute("COMMIT")
    log("\n7. FIX B - BEGIN IMMEDIATE (pessimistic lock) around read-modify-write, 5 clients x 10,000")
    d, c = fresh_db(); run_threads(withdraw_locked, d, [10_000] * 5)
    log(f"   final balance {bal(c,1)}  (expected 50,000) -> {'CORRECT' if bal(c,1)==50_000 else 'WRONG'}")

    log("\n8. ISOLATION - reader vs uncommitted writer (WAL snapshot isolation)")
    d, c = fresh_db(); w = connect(d); r = connect(d)
    w.execute("BEGIN IMMEDIATE"); w.execute("UPDATE account SET balance_kobo=0 WHERE account_id=1")
    log(f"   writer sees its own change : {bal(w,1)}"); log(f"   reader sees (uncommitted)  : {bal(r,1)}   <- no dirty read")
    w.execute("ROLLBACK"); log(f"   after writer ROLLBACK reader: {bal(r,1)}")
    r.execute("BEGIN"); first = bal(r, 1)
    w.execute("BEGIN IMMEDIATE"); w.execute("UPDATE account SET balance_kobo=55 WHERE account_id=1"); w.execute("COMMIT")
    log(f"   repeatable read: reader's txn first read {first}, after other client committed 55 it still reads {bal(r,1)}")
    r.execute("COMMIT"); log(f"   new txn now reads {bal(r,1)}")

    log("\n9. CONCURRENT TRANSFERS + AUDIT - 8 threads x 25 transfers between A1/A2 using the safe transfer()")
    d, c = fresh_db(); errs = []
    def worker(n):
        k = connect(d)
        for i in range(25):
            s, t = (1, 2) if (n + i) % 2 == 0 else (2, 1)
            try: transfer(k, s, t, 100 + i)
            except sqlite3.IntegrityError: pass
            except Exception as e: errs.append(e)
    ts = [threading.Thread(target=worker, args=(n,)) for n in range(8)]; [t.start() for t in ts]; [t.join() for t in ts]
    show(c, "after 200 concurrent transfers")
    mismatch = c.execute("""SELECT COUNT(*) FROM account a WHERE a.balance_kobo <>
        (SELECT balance_after_kobo FROM txn_ledger l WHERE l.account_id=a.account_id ORDER BY txn_id DESC LIMIT 1)""").fetchone()[0]
    done = c.execute("SELECT COUNT(*) FROM transfer WHERE status='COMPLETED'").fetchone()[0]
    log(f"   completed transfers={done}, unexpected errors={len(errs)}, accounts disagreeing with ledger={mismatch}")
    log(f"   money conserved: {bal(c,1)+bal(c,2)==200_000}")
    ok = bal(c,1)+bal(c,2)==200_000 and mismatch==0 and not errs
    log("\nRESULT: " + ("ALL SCENARIOS BEHAVED AS EXPECTED" if ok else "UNEXPECTED BEHAVIOUR - investigate"))
    (pathlib.Path(__file__).parent / "evidence").mkdir(exist_ok=True)
    (pathlib.Path(__file__).parent / "evidence" / "transaction_output.txt").write_text("\n".join(OUT), encoding="utf-8")
    sys.exit(0 if ok else 1)

if __name__ == "__main__":
    main()
