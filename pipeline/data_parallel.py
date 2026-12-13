"""Part I.1 - Data parallelism: split log.txt into N byte ranges, run Parse->Filter->Aggregate
on each range in its own process, merge the partial results on the root.
Usage: python pipeline/data_parallel.py <roll> [log.txt] [workers, default 1,2,4,8]"""
import csv, json, os, re, sys, time
from multiprocessing import Pool

LINE = re.compile(r'^(\S+) \S+ \S+ \[[^\]]*\] "[^"]*" (\d{3}) (\d+)$')
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


# ---- the three stages (shared by all three versions) ----
def parse(lines):
    """Stage 1: raw line -> (ip, status, bytes), or None if the line is malformed."""
    out = []
    for line in lines:
        m = LINE.match(line.rstrip("\r\n"))
        out.append((m.group(1), int(m.group(2)), int(m.group(3))) if m else None)
    return out


def filter_transform(records):
    """Stage 2: drop malformed records, bucket status into 2xx/3xx/4xx/5xx."""
    out = []
    for r in records:
        if r is not None and 200 <= r[1] < 600:
            out.append((r[0], f"{r[1] // 100}xx", r[2]))
    return out


def new_acc():
    return {"total_lines": 0, "ips": {}, "status": {"2xx": 0, "3xx": 0, "4xx": 0, "5xx": 0}}


def aggregate(records, acc, n_lines):
    """Stage 3: per-IP [requests, bytes] and per-bucket counts, added into acc."""
    ips, status = acc["ips"], acc["status"]
    for ip, bucket, nbytes in records:
        e = ips.get(ip)
        if e is None:
            ips[ip] = [1, nbytes]
        else:
            e[0] += 1
            e[1] += nbytes
        status[bucket] += 1
    acc["total_lines"] += n_lines
    return acc


def merge(accs):
    out = new_acc()
    for a in accs:
        out["total_lines"] += a["total_lines"]
        for k, v in a["status"].items():
            out["status"][k] += v
        for ip, (c, b) in a["ips"].items():
            e = out["ips"].setdefault(ip, [0, 0])
            e[0] += c
            e[1] += b
    return out


# ---- data-parallel plumbing ----
def byte_ranges(path, n):
    """N roughly equal byte ranges, each starting at a line start."""
    size = os.path.getsize(path)
    cuts = [0]
    with open(path, "rb") as f:
        for i in range(1, n):
            f.seek(size * i // n)
            f.readline()  # move to the next line start
            cuts.append(f.tell())
    cuts.append(size)
    return [(path, cuts[i], cuts[i + 1]) for i in range(n)]


def process_range(args):
    """Worker: the full Parse -> Filter -> Aggregate sequence on one chunk."""
    path, start, end = args
    with open(path, "rb") as f:
        f.seek(start)
        lines = f.read(end - start).decode().splitlines()
    return aggregate(filter_transform(parse(lines)), new_acc(), len(lines))


def summary(roll, mode, workers, elapsed, acc):
    top_ip, (top_req, _) = max(acc["ips"].items(), key=lambda kv: (kv[1][0], kv[0]))
    return {"roll": roll, "mode": mode, "num_workers": workers,
            "elapsed_seconds": round(elapsed, 3), "total_lines": acc["total_lines"],
            "status_counts": acc["status"], "top_ip": top_ip, "top_ip_requests": top_req}


def save(s, extra=None):
    with open(os.path.join(ROOT, f"summary_{s['mode']}.json"), "w") as f:
        json.dump(s, f, indent=2)
    csv_path = os.path.join(ROOT, "results.csv")
    new = not os.path.exists(csv_path)
    with open(csv_path, "a", newline="") as f:
        w = csv.writer(f)
        if new:
            w.writerow(["mode", "num_workers", "elapsed_seconds", "lines_per_second"])
        w.writerow([s["mode"], s["num_workers"], s["elapsed_seconds"],
                    round(s["total_lines"] / s["elapsed_seconds"])])
    print(json.dumps(s))


def run(roll, log, workers, pool_cls, mode):
    for n in workers:
        with pool_cls(n) as pool:
            pool.map(abs, range(n), chunksize=1)  # start workers before timing: Windows spawn cost isn't the workload
            t0 = time.perf_counter()
            acc = merge(pool.map(process_range, byte_ranges(log, n), chunksize=1))
            elapsed = time.perf_counter() - t0
        save(summary(roll, mode, n, elapsed, acc))


if __name__ == "__main__":
    roll = sys.argv[1]
    log = sys.argv[2] if len(sys.argv) > 2 else os.path.join(ROOT, "log.txt")
    workers = [int(x) for x in sys.argv[3].split(",")] if len(sys.argv) > 3 else [1, 2, 4, 8]
    run(roll, log, workers, Pool, "data_parallel")
