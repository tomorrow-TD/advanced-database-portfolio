// Run through mongos:  docker exec mongos mongosh --quiet /tmp/sharded_demo.js
sh.enableSharding("afripay");
const db2 = db.getSiblingDB("afripay"); db2.accounts.drop();
sh.shardCollection("afripay.accounts", { customer_id: "hashed" });
const docs = []; for (let i = 1; i <= 30000; i++) docs.push({ customer_id: i, account_number: String(i).padStart(10, "0"), branch: ["Ikeja","Abuja","Kano","PH"][i % 4], balance_kobo: 1000 + i });
for (let i = 0; i < docs.length; i += 5000) db2.accounts.insertMany(docs.slice(i, i + 5000));
print("total documents via mongos: " + db2.accounts.countDocuments());
print("\n== data distribution per shard ==");
db2.accounts.getShardDistribution();
function shardsUsed(plan) { const ws = plan.queryPlanner.winningPlan; return ws.shards ? ws.shards.map(s => s.shardName).join(",") : ws.stage; }
print("\n== QUERY ON SHARD KEY (customer_id = 12345) ==");
let e1 = db2.accounts.find({ customer_id: 12345 }).explain("queryPlanner");
print("stage: " + e1.queryPlanner.winningPlan.stage + " | shards contacted: " + shardsUsed(e1));
print("\n== QUERY NOT ON SHARD KEY (account_number = '0000012345') ==");
let e2 = db2.accounts.find({ account_number: "0000012345" }).explain("queryPlanner");
print("stage: " + e2.queryPlanner.winningPlan.stage + " | shards contacted: " + shardsUsed(e2));
print("\n== AGGREGATION runs on all shards and merges at mongos (balance per branch) ==");
db2.accounts.aggregate([{ $group: { _id: "$branch", n: { $sum: 1 }, total_naira: { $sum: { $divide: ["$balance_kobo", 100] } } } }, { $sort: { _id: 1 } }]).forEach(r => print(JSON.stringify(r)));
