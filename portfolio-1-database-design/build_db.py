"""Portfolio 1 - build the schema and prove the constraints work."""
import sqlite3, pathlib, sys

here = pathlib.Path(__file__).parent
(here / "evidence").mkdir(exist_ok=True)
out = []
def log(s=""):
    print(s); out.append(s)

con = sqlite3.connect(":memory:")
con.execute("PRAGMA foreign_keys = ON")
con.executescript((here / "schema.sql").read_text())

log("== TABLES, COLUMNS AND FOREIGN KEYS ==")
for (t,) in con.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name"):
    log(f"\n[{t}]")
    for cid, name, typ, notnull, dflt, pk in con.execute(f"PRAGMA table_info({t})"):
        log(f"  {name:20} {typ:8} {'NOT NULL' if notnull else '        '} {'PK' if pk else ''}")
    for fk in con.execute(f"PRAGMA foreign_key_list({t})"):
        log(f"  FK {fk[3]} -> {fk[2]}.{fk[4]}")

# valid seed rows
con.execute("INSERT INTO branch VALUES (1,'Ikeja Main','Lagos','Lagos')")
con.execute("INSERT INTO customer(customer_id,full_name,email,phone,bvn,branch_id) VALUES (1,'Ada Obi','ada@x.ng','0801',?,1)", ("12345678901",))
con.execute("INSERT INTO customer(customer_id,full_name,email,phone,bvn,branch_id) VALUES (2,'Tunde Bello','tb@x.ng','0802',?,1)", ("12345678902",))
con.execute("INSERT INTO account(account_id,account_number,customer_id,account_type,balance_kobo) VALUES (1,'0000000001',1,'SAVINGS',100000)")
con.execute("INSERT INTO account(account_id,account_number,customer_id,account_type,balance_kobo) VALUES (2,'0000000002',2,'CURRENT',50000)")

tests = [
 ("Duplicate email (UNIQUE)", "INSERT INTO customer(full_name,email,phone,bvn,branch_id) VALUES ('Dup','ada@x.ng','0809','12345678909',1)"),
 ("BVN wrong length (CHECK)", "INSERT INTO customer(full_name,email,phone,bvn,branch_id) VALUES ('Bad','b@x.ng','0808','123',1)"),
 ("Customer with non-existent branch (FK)", "INSERT INTO customer(full_name,email,phone,bvn,branch_id) VALUES ('Orphan','o@x.ng','0807','12345678907',99)"),
 ("Negative balance / overdraft (CHECK)", "UPDATE account SET balance_kobo = balance_kobo - 999999 WHERE account_id = 1"),
 ("Invalid account type (CHECK)", "INSERT INTO account(account_number,customer_id,account_type) VALUES ('0000000003',1,'GOLD')"),
 ("Zero-amount transfer (CHECK)", "INSERT INTO transfer(from_account_id,to_account_id,amount_kobo,reference) VALUES (1,2,0,'R1')"),
 ("Self transfer (CHECK)", "INSERT INTO transfer(from_account_id,to_account_id,amount_kobo,reference) VALUES (1,1,100,'R2')"),
 ("Duplicate transfer reference / idempotency (UNIQUE)", None),
 ("Delete a customer who owns accounts (FK RESTRICT)", "DELETE FROM customer WHERE customer_id = 1"),
]
log("\n== CONSTRAINT TESTS (each row below SHOULD be rejected) ==")
ok = True
for name, sql in tests:
    try:
        if sql is None:
            con.execute("INSERT INTO transfer(from_account_id,to_account_id,amount_kobo,reference) VALUES (1,2,100,'REF-A')")
            con.execute("INSERT INTO transfer(from_account_id,to_account_id,amount_kobo,reference) VALUES (1,2,100,'REF-A')")
        else:
            con.execute(sql)
        log(f"FAIL (accepted!) : {name}"); ok = False
    except sqlite3.IntegrityError as e:
        log(f"PASS rejected    : {name}\n                   -> {e}")
log("\nRESULT: " + ("all constraints enforced" if ok else "SOME CONSTRAINTS NOT ENFORCED"))
(here / "evidence" / "constraint_tests.txt").write_text("\n".join(out), encoding="utf-8")
sys.exit(0 if ok else 1)
