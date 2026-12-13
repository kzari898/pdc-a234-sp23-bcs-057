# pdc-a234-sp23-bcs-057 — CSC334 Assignment 3 & 4

Roll: `SP23-BCS-057`. Python 3.12; `log.txt` and `image.raw` are not committed — regenerate them:

```
python gen_log.py SP23-BCS-057 log.txt
python gen_image.py SP23-BCS-057 image.raw
```

| Part | Run | Output |
|---|---|---|
| I.1 data parallel (`multiprocessing.Pool`, byte-range chunks) | `python pipeline/data_parallel.py SP23-BCS-057` | `summary_data_parallel.json`, rows in `results.csv` |
| I.2 task/pipeline parallel (3 processes + queues) | `python pipeline/pipeline.py SP23-BCS-057` | `summary_pipeline.json`, throughput printed |
| I.3 threaded (same code, `ThreadPool`) | `python pipeline/threaded.py SP23-BCS-057` | `summary_threaded.json` |
| I plot | `python pipeline/plot_speedup.py` | `speedup.png` + table |
| II Bully election (XML-RPC) | `python election/node.py --id 0` … `--id 4` (5 terminals), or `python election/test_failover.py 2` | `election_log.txt` |
| III GPU blur (CUDA, Kaggle T4) | upload `gpu/kaggle_blur.ipynb` to Kaggle, GPU T4, Run All | `gpu/results/kernel_metrics_{naive,optimized,async}.json`, `kaggle_output.txt`, `async_timeline.png` (from nsys via `gpu/plot_timeline.py`) |
| IV cloud vs edge | `bash cloud_edge/run_both.sh codespace <name>` (or `vm <key.pem> <user@ip>`) | `cloud_edge/timings.txt` |
| V MapReduce (Spark standalone, Option B) | `bash mapreduce/start_cluster.sh 2` (Codespace / Linux) or `powershell -File mapreduce/start_cluster.ps1 -Workers 2`, then `python mapreduce/spark_job.py SP23-BCS-057 1` and `... 2` | `mapreduce_metrics.json` |

Hadoop Streaming equivalent of Part V: `mapreduce/mapper.py` + `mapreduce/reducer.py`
(local check: `python mapreduce/mapper.py < log.txt | sort | python mapreduce/reducer.py`).

Timings in Part I start after the worker processes are up (Windows `spawn` start-up is not the workload).
All three pipeline versions produce identical counts, which checks them against each other.
Every GPU version checks its output pixel-for-pixel against a CPU reference before writing metrics.

Report: `python report/build_report.py` rebuilds `report/SP23-BCS-057.pdf` from the result files above (needs Microsoft Edge).
Screenshots are in `screenshots/`.
