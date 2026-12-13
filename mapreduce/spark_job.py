"""Part V - top-20 requested paths with MapReduce on a Spark standalone cluster (Option B).
Same map/reduce logic as mapper.py/reducer.py: map line -> (path, 1), reduceByKey(+), take top 20.
Usage: python mapreduce/spark_job.py <roll> <workers> [--master spark://127.0.0.1:7077] [--hold SECONDS]
Each worker is started with 1 core, so spark.cores.max=<workers> puts one executor on each of <workers> workers."""
import argparse, json, os, re, time
from operator import add

from pyspark.sql import SparkSession

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PATTERN = re.compile(r'"[A-Z]+ (\S+) HTTP')


def mapper(line):
    m = PATTERN.search(line)
    return [(m.group(1), 1)] if m else []


ap = argparse.ArgumentParser()
ap.add_argument("roll")
ap.add_argument("workers", type=int)
ap.add_argument("--master", default="spark://127.0.0.1:7077")
ap.add_argument("--log", default=os.path.join(ROOT, "log.txt"))
ap.add_argument("--hold", type=int, default=0, help="keep the app alive N s after the job, for UI screenshots")
a = ap.parse_args()

spark = (SparkSession.builder.master(a.master).appName(f"top-paths-{a.workers}w")
         .config("spark.cores.max", a.workers).config("spark.executor.cores", 1)
         .config("spark.executor.memory", "1g").getOrCreate())
sc = spark.sparkContext
while sc._jsc.sc().getExecutorMemoryStatus().size() - 1 < a.workers:  # wait for executors (minus the driver)
    time.sleep(0.5)
sc.parallelize(range(64), 16).map(lambda x: x).count()  # warm-up: start Python workers on every executor, untimed

t0 = time.perf_counter()
top = (sc.textFile("file:///" + a.log.replace("\\", "/"), minPartitions=8)
       .flatMap(mapper)                                 # map:    (path, 1)
       .reduceByKey(add)                                # reduce: sum per path
       .takeOrdered(20, key=lambda kv: (-kv[1], kv[0])))  # top 20 by count
elapsed = time.perf_counter() - t0

for path, c in top:
    print(f"{path}\t{c}")
metrics = {"roll": a.roll, "workers": a.workers, "elapsed_seconds": round(elapsed, 3),
           "top_path": top[0][0], "top_count": top[0][1]}
path = os.path.join(ROOT, "mapreduce_metrics.json")  # one file, one entry per worker count (1 and >=2)
runs = json.load(open(path)) if os.path.exists(path) else []
runs = sorted([r for r in runs if r["workers"] != a.workers] + [metrics], key=lambda r: r["workers"])
with open(path, "w") as f:
    json.dump(runs, f, indent=2)
print(json.dumps(metrics))
time.sleep(a.hold)
spark.stop()
