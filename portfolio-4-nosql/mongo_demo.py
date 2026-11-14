"""Portfolio 4 - Document model (MongoDB) for AfriPay.

Uses the real pymongo API. If env MONGO_URI is set it talks to a real MongoDB server;
otherwise it runs against `mongomock` (in-memory emulation) so the logic can be tested anywhere.
The backend used is printed in the output so the evidence is not misleading.
"""
import os, json, pathlib, datetime as dt, random

OUT = []
def log(s=""): print(s); OUT.append(s)

uri = os.environ.get("MONGO_URI")
if uri:
    import pymongo; client = pymongo.MongoClient(uri); backend = f"REAL MongoDB ({uri.split('@')[-1]})"
else:
    import mongomock as pymongo; client = pymongo.MongoClient(); backend = "mongomock (in-memory EMULATION, not a real server)"
client.drop_database("afripay"); db = client["afripay"]
log(f"Backend: {backend}\n")

# ---------------------------------------------------------------- model
# customers: accounts EMBEDDED (read together, bounded size, owned by the customer)
# transactions: REFERENCE account_id (unbounded, grows forever -> never embed)
# notifications: variable attributes per channel -> schema flexibility
rnd = random.Random(7)
customers = [{
    "_id": i, "full_name": f"Customer {i}", "email": f"c{i}@afripay.test", "branch": {"name": "Ikeja", "state": "Lagos"},
    "kyc": {"bvn": f"{i:011d}", "tier": rnd.choice([1, 2, 3])},
    "accounts": [{"account_number": f"{i:07d}{k:03d}", "type": rnd.choice(["SAVINGS", "CURRENT"]), "balance_kobo": 0, "status": "ACTIVE"} for k in range(rnd.randint(1, 2))],
    **({"business": {"name": f"Biz {i}", "rc_number": f"RC{i}"}} if i % 7 == 0 else {}),   # optional sub-document only some customers have
} for i in range(1, 201)]
db.customers.insert_many(customers)

txns = []
for n in range(5000):
    c = rnd.choice(customers); a = rnd.choice(c["accounts"])
    kind = rnd.choice(["DEPOSIT", "WITHDRAWAL", "TRANSFER_OUT", "TRANSFER_IN"])
    t = {"account_number": a["account_number"], "customer_id": c["_id"], "type": kind, "amount_kobo": rnd.randint(1_000, 500_000),
         "at": dt.datetime(2025, 1, 1) + dt.timedelta(minutes=rnd.randint(0, 60 * 24 * 300)), "channel": rnd.choice(["MOBILE", "USSD", "WEB", "BRANCH"])}
    if kind.startswith("TRANSFER"): t["counterparty"] = {"bank": rnd.choice(["GTB", "Zenith", "UBA", "Access"]), "account": f"{rnd.randint(1,10**10-1):010d}"}
    txns.append(t)
db.transactions.insert_many(txns)
db.notifications.insert_many([
    {"customer_id": 1, "channel": "SMS", "to": "08010000001", "text": "Debit alert", "sent": True},
    {"customer_id": 1, "channel": "PUSH", "device_token": "abc123", "payload": {"title": "Credit alert", "deep_link": "/txns/9"}, "sent": False},
    {"customer_id": 2, "channel": "EMAIL", "to": "c2@afripay.test", "subject": "Statement", "attachments": ["stmt_2025_03.pdf"], "sent": True}])

db.transactions.create_index([("account_number", 1), ("at", -1)])
db.customers.create_index("email", unique=True)
db.notifications.create_index([("customer_id", 1), ("sent", 1)])

log("collections: " + ", ".join(f"{n}={db[n].count_documents({})}" for n in ("customers", "transactions", "notifications")))
log("\nSample customer document (accounts embedded, optional 'business' sub-document):")
log(json.dumps(db.customers.find_one({"_id": 7}), indent=2, default=str))

# ---------------------------------------------------------------- operations
log("\n--- Q1  one read returns customer + all accounts (no join needed)")
c1 = db.customers.find_one({"email": "c10@afripay.test"}, {"full_name": 1, "accounts.account_number": 1, "accounts.type": 1})
log(json.dumps(c1, default=str))

log("\n--- Q2  last 3 transactions of an account (served by compound index account_number+at on a real server)")
acct = customers[4]["accounts"][0]["account_number"]
for t in db.transactions.find({"account_number": acct}).sort("at", -1).limit(3): log(f"  {t['at']:%Y-%m-%d %H:%M} {t['type']:13} {t['amount_kobo']:>8}")

log("\n--- Q3  aggregation: total WITHDRAWAL value per channel")
for r in db.transactions.aggregate([{"$match": {"type": "WITHDRAWAL"}},
        {"$group": {"_id": "$channel", "count": {"$sum": 1}, "naira": {"$sum": {"$divide": ["$amount_kobo", 100]}}}}, {"$sort": {"naira": -1}}]):
    log(f"  {r['_id']:7} count={r['count']:4} naira={r['naira']:,.0f}")

log("\n--- Q4  flexible schema: customers that have a business profile")
log("  ids: " + str([c["_id"] for c in db.customers.find({"business": {"$exists": True}}, {"_id": 1}).limit(5)]) + " ...")

log("\n--- Q5  update an embedded account balance atomically (single-document atomicity)")
res = db.customers.update_one({"_id": 1, "accounts.account_number": customers[0]["accounts"][0]["account_number"]},
                              {"$inc": {"accounts.$.balance_kobo": 250_000}})
log(f"  matched={res.matched_count} modified={res.modified_count}  new balance={db.customers.find_one({'_id':1})['accounts'][0]['balance_kobo']}")

log("\n--- Q6  notifications with different shapes in ONE collection")
for n in db.notifications.find({}, {"_id": 0, "customer_id": 1, "channel": 1}): log("  " + json.dumps(n))

# simple assertions so the script FAILS if something is wrong
assert c1 and len(c1["accounts"]) >= 1 and res.modified_count == 1
assert db.transactions.count_documents({}) == 5000
log("\nRESULT: all checks passed")
(pathlib.Path(__file__).parent / "evidence").mkdir(exist_ok=True)
(pathlib.Path(__file__).parent / "evidence" / "mongo_output.txt").write_text("\n".join(OUT), encoding="utf-8")
