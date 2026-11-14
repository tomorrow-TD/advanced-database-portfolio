"""Generate a reproducible synthetic dataset (fixed random seed) for AfriPay."""
import sqlite3, random, pathlib, datetime

ROOT = pathlib.Path(__file__).resolve().parent
SCHEMA = ROOT.parent / "portfolio-1-database-design" / "schema.sql"
DB = ROOT / "afripay.db"
N_CUST, N_ACC, N_TXN = 5_000, 7_500, 200_000

def build():
    if DB.exists(): DB.unlink()
    rnd = random.Random(42)
    con = sqlite3.connect(DB)
    con.executescript(SCHEMA.read_text())
    cities = [("Ikeja","Lagos"),("Abuja Central","FCT"),("Kano Main","Kano"),("Port Harcourt","Rivers"),
              ("Ibadan Ring Rd","Oyo"),("Enugu","Enugu"),("Kaduna","Kaduna"),("Ilorin","Kwara")]
    con.executemany("INSERT INTO branch(branch_name,city,state) VALUES (?,?,?)", [(f"{c} Branch", c, s) for c, s in cities])
    con.executemany("INSERT INTO customer(full_name,email,phone,bvn,branch_id,created_at) VALUES (?,?,?,?,?,?)",
        [(f"Customer {i}", f"c{i}@afripay.test", f"080{i:08d}", f"{i:011d}", rnd.randint(1, 8),
          f"2025-{rnd.randint(1,12):02d}-{rnd.randint(1,28):02d} 09:00:00") for i in range(1, N_CUST + 1)])
    con.executemany("INSERT INTO account(account_number,customer_id,account_type,balance_kobo) VALUES (?,?,?,0)",
        [(f"{i:010d}", i if i <= N_CUST else rnd.randint(1, N_CUST), rnd.choice(["SAVINGS","CURRENT"])) for i in range(1, N_ACC + 1)])
    bal = [0] * (N_ACC + 1)
    start = datetime.datetime(2025, 1, 1)
    rows = []
    for k in range(N_TXN):
        a = rnd.randint(1, N_ACC)
        ts = (start + datetime.timedelta(minutes=rnd.randint(0, 60 * 24 * 330))).strftime("%Y-%m-%d %H:%M:%S")
        amt = rnd.randint(100, 500_000) * 100 // 100
        if bal[a] < amt or rnd.random() < 0.55:
            t = "DEPOSIT"; bal[a] += amt
        else:
            t = "WITHDRAWAL"; bal[a] -= amt
        rows.append((a, None, t, amt, bal[a], ts))
    con.executemany("INSERT INTO txn_ledger(account_id,transfer_id,txn_type,amount_kobo,balance_after_kobo,created_at) VALUES (?,?,?,?,?,?)", rows)
    con.executemany("UPDATE account SET balance_kobo=? WHERE account_id=?", [(bal[i], i) for i in range(1, N_ACC + 1)])
    con.commit()
    return con

if __name__ == "__main__":
    c = build()
    for t in ("branch","customer","account","txn_ledger"):
        print(t, c.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0])
