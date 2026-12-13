#!/usr/bin/env bash
# Part V Option B (Linux / Codespaces): Spark standalone master + N workers, each its own JVM process.
# Usage: bash mapreduce/start_cluster.sh [workers=2]     Master UI: port 8080. Stop: pkill -f deploy.master; pkill -f deploy.worker
set -euo pipefail
N=${1:-2}
SPARK_HOME=$(python -c "import pyspark, os; print(os.path.dirname(pyspark.__file__))")
mkdir -p /tmp/spark-logs
nohup "$SPARK_HOME/bin/spark-class" org.apache.spark.deploy.master.Master --host 127.0.0.1 --port 7077 --webui-port 8080 \
  > /tmp/spark-logs/master.log 2>&1 &
sleep 6
for i in $(seq 1 "$N"); do
  nohup "$SPARK_HOME/bin/spark-class" org.apache.spark.deploy.worker.Worker spark://127.0.0.1:7077 \
    --cores 1 --memory 1g --webui-port $((8080 + i)) > "/tmp/spark-logs/worker$i.log" 2>&1 &
done
sleep 6
curl -s http://127.0.0.1:8080/json/ | python -c "import json,sys; d=json.load(sys.stdin); print('alive workers:', d['aliveworkers'])"
