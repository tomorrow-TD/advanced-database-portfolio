#!/bin/sh
# Initialise the sharded cluster started by docker-compose.sharded.yml and load data. Run from this folder.
set -e
m() { docker exec "$1" mongosh --quiet --port "$2" --eval "$3"; }
m cfg1 27019 'rs.initiate({_id:"cfgrs",configsvr:true,members:[{_id:0,host:"cfg1:27019"}]})' >/dev/null
m s1a 27018 'rs.initiate({_id:"shard1",members:[{_id:0,host:"s1a:27018"},{_id:1,host:"s1b:27018"}]})' >/dev/null
m s2a 27018 'rs.initiate({_id:"shard2",members:[{_id:0,host:"s2a:27018"},{_id:1,host:"s2b:27018"}]})' >/dev/null
sleep 15
docker restart mongos >/dev/null; sleep 8
m mongos 27017 'sh.addShard("shard1/s1a:27018,s1b:27018"); sh.addShard("shard2/s2a:27018,s2b:27018")' >/dev/null
echo "setup done"
