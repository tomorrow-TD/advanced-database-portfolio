// Run on a real MongoDB:  mongosh "mongodb://localhost:27017/afripay" mongosh_script.js
// EXECUTED against MongoDB 7 (3-node replica set, Docker) - output in evidence/mongosh_real_output.txt. Run mongo_demo.py first to seed data.
db.transactions.createIndex({ account_number: 1, at: -1 });
db.customers.createIndex({ email: 1 }, { unique: true });

// Document validation = optional schema enforcement
db.runCommand({ collMod: "customers", validator: { $jsonSchema: {
  bsonType: "object", required: ["full_name", "email", "accounts"],
  properties: { accounts: { bsonType: "array", minItems: 1, items: { bsonType: "object", required: ["account_number", "balance_kobo"],
    properties: { balance_kobo: { bsonType: ["long", "int"], minimum: 0 } } } } } } } });

// Last 3 transactions, and the plan showing index use (look for IXSCAN, not COLLSCAN)
const ex = db.transactions.find({ account_number: "0000005000" }).sort({ at: -1 }).limit(3).explain("executionStats");
print("winning plan stage: " + JSON.stringify(ex.queryPlanner.winningPlan).match(/IXSCAN|COLLSCAN/)[0] + " | docsExamined=" + ex.executionStats.totalDocsExamined + " | keysExamined=" + ex.executionStats.totalKeysExamined);

// Multi-document ACID transfer (needs a replica set - see Portfolio 5)
db.customers.updateOne({_id:7},{$set:{"accounts.0.balance_kobo":5000,"accounts.1.balance_kobo":0}});
const s = db.getMongo().startSession(); s.startTransaction();
try {
  const c = s.getDatabase("afripay").customers;
  const r = c.updateOne({ "accounts.account_number": "0000007000", "accounts.balance_kobo": { $gte: 1000 } }, { $inc: { "accounts.$.balance_kobo": -1000 } });
  if (r.modifiedCount !== 1) throw new Error("insufficient funds");
  c.updateOne({ "accounts.account_number": "0000007001" }, { $inc: { "accounts.$.balance_kobo": 1000 } });
  s.commitTransaction(); print("COMMITTED: moved 1000 kobo");
} catch (e) { s.abortTransaction(); print("rolled back: " + e.message); }

printjson(db.customers.findOne({_id:7},{accounts:1}));

// Rollback case: overdraw -> whole transaction aborts, nothing changes
const s2 = db.getMongo().startSession(); s2.startTransaction();
try {
  const c = s2.getDatabase("afripay").customers;
  c.updateOne({ "accounts.account_number": "0000007001" }, { $inc: { "accounts.$.balance_kobo": 777 } });
  const r = c.updateOne({ "accounts.account_number": "0000007000", "accounts.balance_kobo": { $gte: 999999 } }, { $inc: { "accounts.$.balance_kobo": -999999 } });
  if (r.modifiedCount !== 1) throw new Error("insufficient funds");
  s2.commitTransaction();
} catch (e) { s2.abortTransaction(); print("ROLLED BACK: " + e.message); }
printjson(db.customers.findOne({_id:7},{accounts:1}));
