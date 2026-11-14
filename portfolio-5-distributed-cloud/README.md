# Portfolio 5 – Distributed and Cloud Database Exercise (AfriPay Microfinance Bank)

## Architecture proposed for AfriPay
```
Mobile/USSD/Web  ->  API layer  ->  Router
                                     |-- Relational core (ledger, ACID): 1 primary + 2 synchronous/semi-sync replicas in 3 availability zones
                                     |-- MongoDB sharded cluster (profiles, notifications, activity): shard key = customer_id (hashed), 3-member replica set per shard
                                     `-- Redis (idempotency keys, session, balance cache)
Analytics/reporting reads -> async read replica      Backups -> point-in-time recovery to object storage, cross-region copy
```
Cloud deployment option: managed services (e.g. Amazon RDS/Aurora PostgreSQL Multi-AZ + MongoDB Atlas + ElastiCache) so patching, failover and backups are handled by the provider; trade-off is cost and less low-level control. Data-residency: a Nigerian bank must check CBN/NDPR rules before choosing a region.

## Concepts applied to this case study
| Concept | Decision for AfriPay | Reason |
|---|---|---|
| **Replication** | Ledger: synchronous (or majority write concern) to at least one replica in another AZ. Reports: async replica | Losing an acknowledged transfer is unacceptable (RPO≈0); reports tolerate lag |
| **Sharding** | Hash on `account_number`/`customer_id` | Even distribution; all of one account's activity on one shard; avoids hot shard from sequential IDs. Cost: queries without the key scatter-gather; cross-shard transfers need 2-phase commit or a saga |
| **CAP / consistency** | Ledger: **CP** – refuse a transfer rather than risk divergent balances during a partition. Notifications/feeds: **AP** – eventual consistency is fine | Matches business risk per data type |
| **Availability** | Automatic leader election on primary failure (seconds); clients retry using idempotency `reference` | Prevents duplicate transfers during failover |
| **Deployment** | Infrastructure-as-code, backups + PITR, monitoring of replication lag | Operational evidence of resilience |

## Implementation evidence
1. [shard_replica_sim.py](shard_replica_sim.py) → [evidence/sim_output.txt](evidence/sim_output.txt). Each node is a **real separate SQLite file**; the router/replication logic is written by me. It demonstrates:
   * **Hash sharding**: 30,000 accounts split ~10,130 / 9,981 / 9,889; a shard-key lookup touches one shard; a non-key query must scatter-gather all three.
   * **Resharding cost**: with naive `hash % N`, going from 3 to 4 shards would move **76%** of keys – why consistent hashing/chunks are used.
   * **Replication lag**: after a withdrawal, primary and replica 1 show 40,000 while lagging replica 2 still shows 100,000 (stale read).
   * **Failover data loss**: promoting a replica that is one operation behind loses the last acknowledged write; synchronous/majority writes remove that at a latency cost.
2. [docker-compose.yml](docker-compose.yml) – 3-node MongoDB replica set, **executed**: `rs.initiate`, a `w:"majority"` write, then `docker stop mongo1` (the primary). mongo2 was elected PRIMARY, the majority-acknowledged document survived (RPO = 0), and mongo1 rejoined as SECONDARY after `docker start`. Output: [evidence/replicaset_real_output.txt](evidence/replicaset_real_output.txt), image [P5_replicaset_failover.png](evidence/P5_replicaset_failover.png).

3. **Real sharded cluster:** [docker-compose.sharded.yml](docker-compose.sharded.yml) (config-server replica set, two 2-node shard replica sets, one `mongos` router), initialised by [setup_sharded.sh](setup_sharded.sh) and exercised by [sharded_demo.js](sharded_demo.js). `afripay.accounts` was sharded on a **hashed `customer_id`**; 30,000 documents were inserted through `mongos` and split **14,779 / 15,221** between shard1 and shard2. A query on the shard key was routed to **one shard** (`SINGLE_SHARD`); a query on `account_number` (not the key) was a **`SHARD_MERGE` across both shards**; an aggregation ran on all shards and merged at the router. Output: [evidence/sharded_cluster_real_output.txt](evidence/sharded_cluster_real_output.txt), image [P5_sharded_cluster.png](evidence/P5_sharded_cluster.png). This confirms on a real cluster what the simulation predicted.

> **Limits.** The sharding/replication-lag simulation runs on **one machine** and illustrates concepts; the replica-set test is a real 3-node cluster but all three nodes run on one laptop (Docker), so it demonstrates election and majority writes, **not** multi-zone network latency or a managed cloud deployment. The sharded cluster has a single config server (production uses a 3-member config replica set), and every container runs on one laptop. **No cloud-provider or multi-machine deployment was done** (it needs a cloud account); the cloud section is a design discussion.
