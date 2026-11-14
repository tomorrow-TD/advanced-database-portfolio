"""Portfolio 5 - Runnable simulation of sharding, replication, lag and failover for AfriPay.
Each 'node' is a real separate SQLite database file; routing/replication logic is ours.
This is a SIMULATION of the concepts on one machine, not a real multi-server cluster."""
import sqlite3, hashlib, tempfile, pathlib, collections

OUT = []
def log(s=""): print(s); OUT.append(s)
base = pathlib.Path(tempfile.mkdtemp())
DDL = "CREATE TABLE account(account_number TEXT PRIMARY KEY, balance_kobo INTEGER NOT NULL)"

def node(name):
    c = sqlite3.connect(base / f"{name}.db"); c.execute(DDL); return c

# ---------- 1. SHARDING (hash on account_number across 3 shards)
shards = [node(f"shard{i}") for i in range(3)]
def shard_of(acct): return int(hashlib.md5(acct.encode()).hexdigest(), 16) % len(shards)
accts = [f"{i:010d}" for i in range(1, 30001)]
for a in accts: shards[shard_of(a)].execute("INSERT INTO account VALUES (?,?)", (a, 100_000))
[s.commit() for s in shards]
log("1. HASH SHARDING - 30,000 accounts over 3 shards")
for i, s in enumerate(shards): log(f"   shard{i}: {s.execute('SELECT COUNT(*) FROM account').fetchone()[0]} rows")
log("   point lookup by shard key touches ONE shard: account 0000004321 -> shard%d" % shard_of("0000004321"))
log("   query WITHOUT shard key (balance > 99999) must scatter-gather ALL 3 shards: "
    + str(sum(s.execute("SELECT COUNT(*) FROM account WHERE balance_kobo>99999").fetchone()[0] for s in shards)) + " rows")
# resharding cost
moved = sum(1 for a in accts if shard_of(a) != int(hashlib.md5(a.encode()).hexdigest(), 16) % 4)
log(f"   adding a 4th shard with naive hash%N would re-home {moved/len(accts):.0%} of keys -> use consistent hashing / chunk-based sharding in production")

# ---------- 2. REPLICATION (async primary -> 2 replicas) with lag
primary, r1, r2 = node("primary"), node("replica1"), node("replica2")
oplog = []
def write(acct, bal):
    primary.execute("INSERT OR REPLACE INTO account VALUES (?,?)", (acct, bal)); primary.commit(); oplog.append((acct, bal))
applied = {"r1": 0, "r2": 0}
def replicate(name, conn, upto=None):
    end = len(oplog) if upto is None else upto
    for acct, bal in oplog[applied[name]:end]: conn.execute("INSERT OR REPLACE INTO account VALUES (?,?)", (acct, bal))
    conn.commit(); applied[name] = end
def read(conn, a): r = conn.execute("SELECT balance_kobo FROM account WHERE account_number=?", (a,)).fetchone(); return r[0] if r else None

log("\n2. ASYNC REPLICATION - write to primary, read from replicas")
write("0000000001", 100_000); replicate("r1", r1); replicate("r2", r2)
write("0000000001", 40_000)           # customer withdraws
replicate("r1", r1)                   # r1 caught up, r2 lagging
log(f"   primary={read(primary,'0000000001')}  replica1={read(r1,'0000000001')}  replica2(lagging)={read(r2,'0000000001')}")
log("   -> reading replica2 shows STALE balance 100000: eventual consistency. Banking mitigation: read-your-writes from primary for balance/transfer screens; replicas for statements/reports.")

# ---------- 3. FAILOVER and durability trade-off
log("\n3. FAILOVER - primary crashes")
write("0000000001", 25_000)           # acknowledged to client, but replicated nowhere yet
lost_if_async = read(primary, "0000000001")
replicate("r1", r1); replicate("r2", r2)   # (set up for the sync case below)
log("   ASYNC: if primary died before replication, promoting a replica loses the last acknowledged write (data loss = RPO > 0).")
write("0000000001", 10_000)
replicate("r1", r1, len(oplog) - 1)  # r1 behind by one op when primary dies
new_primary = r1 if applied["r1"] >= applied["r2"] else r2
log(f"   promoted replica has balance {read(new_primary,'0000000001')} but the old primary acknowledged 10000 -> 1 write lost.")
log("   SYNC / majority write concern: ack only after >=1 replica applies it -> RPO=0 but each write waits on the network (higher latency, lower availability if replicas are down).")

# ---------- assertions
assert sum(s.execute("SELECT COUNT(*) FROM account").fetchone()[0] for s in shards) == 30000
assert read(r2, "0000000001") != read(primary, "0000000001")
log("\nRESULT: simulation completed; assertions passed")
(pathlib.Path(__file__).parent / "evidence").mkdir(exist_ok=True)
(pathlib.Path(__file__).parent / "evidence" / "sim_output.txt").write_text("\n".join(OUT), encoding="utf-8")
