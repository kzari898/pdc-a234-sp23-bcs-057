"""Part I.3 - The data-parallel version with threads instead of processes; nothing else changes.
Usage: python pipeline/threaded.py <roll> [log.txt] [workers, default 1,2,4,8]"""
import os, sys
from multiprocessing.pool import ThreadPool  # same API as Pool, but threads in one process (one GIL)

from data_parallel import ROOT, run

if __name__ == "__main__":
    roll = sys.argv[1]
    log = sys.argv[2] if len(sys.argv) > 2 else os.path.join(ROOT, "log.txt")
    workers = [int(x) for x in sys.argv[3].split(",")] if len(sys.argv) > 3 else [1, 2, 4, 8]
    run(roll, log, workers, ThreadPool, "threaded")
