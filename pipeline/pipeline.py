"""Part I.2 - Task (pipeline) parallelism: Parse, Filter and Aggregate run as three concurrent
processes joined by queues. While chunk i is aggregated, chunk i+1 is filtered and i+2 parsed.
Usage: python pipeline/pipeline.py <roll> [log.txt] [chunk_lines, default 20000]"""
import os, sys, time
from multiprocessing import Barrier, Process, Queue

from data_parallel import ROOT, aggregate, filter_transform, new_acc, parse, save, summary

DONE = None  # end-of-stream marker passed down the pipeline


def parse_stage(log, chunk, out_q, ready):
    ready.wait()
    with open(log) as f:
        while True:
            lines = [l for _, l in zip(range(chunk), f)]
            if not lines:
                break
            out_q.put((len(lines), parse(lines)))
    out_q.put(DONE)


def filter_stage(in_q, out_q, ready):
    ready.wait()
    while (item := in_q.get()) is not DONE:
        n, records = item
        out_q.put((n, filter_transform(records)))
    out_q.put(DONE)


def aggregate_stage(in_q, result_q, ready):
    ready.wait()
    acc = new_acc()
    while (item := in_q.get()) is not DONE:
        aggregate(item[1], acc, item[0])
    result_q.put(acc)


if __name__ == "__main__":
    roll = sys.argv[1]
    log = sys.argv[2] if len(sys.argv) > 2 else os.path.join(ROOT, "log.txt")
    chunk = int(sys.argv[3]) if len(sys.argv) > 3 else 20000

    q1, q2, q3 = Queue(maxsize=8), Queue(maxsize=8), Queue()  # bounded: back-pressure between stages
    ready = Barrier(4)  # 3 stages + main: start the clock once every process is up, as data_parallel does
    stages = [Process(target=parse_stage, args=(log, chunk, q1, ready)),
              Process(target=filter_stage, args=(q1, q2, ready)),
              Process(target=aggregate_stage, args=(q2, q3, ready))]
    for p in stages:
        p.start()
    ready.wait()
    t0 = time.perf_counter()
    acc = q3.get()  # read before join, or a full queue can deadlock
    for p in stages:
        p.join()
    s = summary(roll, "pipeline", len(stages), time.perf_counter() - t0, acc)
    save(s)
    print(f"pipeline throughput: {s['total_lines'] / s['elapsed_seconds']:,.0f} lines/s")
