"""Builds report/SP23-BCS-057.html from the real result files, then prints it to PDF with headless Edge.
Usage: python report/build_report.py"""
import base64, csv, html, json, os, re, subprocess

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
R = lambda *p: os.path.join(ROOT, *p)
EDGE = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
ROLL = "SP23-BCS-057"


def img(path, width="100%"):
    data = base64.b64encode(open(R(path), "rb").read()).decode()
    return f'<img src="data:image/png;base64,{data}" style="width:{width}">'


def shot(name, html_body, width=1100):
    """Real screenshot (headless Edge) of a file excerpt rendered as a terminal view."""
    page = R("screenshots", f"{name}.html")
    open(page, "w", encoding="utf-8").write(
        "<html><body style='margin:0;background:#1e1e1e'><pre style='font:13px Consolas,monospace;"
        f"color:#d4d4d4;padding:10px 14px;margin:0;white-space:pre-wrap'>{html_body}</pre></body></html>")
    lines = html_body.count("\n") + 1
    subprocess.run([EDGE, "--headless=new", "--disable-gpu", "--hide-scrollbars",
                    f"--window-size={width},{lines * 15 + 22}", f"--screenshot={R('screenshots', name + '.png')}",
                    "file:///" + page.replace("\\", "/")], check=True, capture_output=True)
    os.remove(page)
    return f"screenshots/{name}.png"


def mark(line):
    esc = html.escape(line)
    for key, color in (("KILLED", "#f44747"), ("FAILURE DETECTED", "#ffcc00"), ("ELECTED", "#4ec9b0"),
                       ("RECOVERED", "#4ec9b0"), ("missed heartbeat", "#ce9178"), ("smem", "#ffcc00"),
                       ("verify vs CPU reference: OK", "#4ec9b0"), ("overlap saved", "#ffcc00")):
        if key in line:
            return f"<span style='color:{color};font-weight:bold'>{esc}</span>"
    return esc


# ---------------- data ----------------
summaries = {m: json.load(open(R(f"summary_{m}.json"))) for m in ("data_parallel", "pipeline", "threaded")}
rows = list(csv.DictReader(open(R("results.csv"))))
t = {(r["mode"], int(r["num_workers"])): float(r["elapsed_seconds"]) for r in rows}
base = t[("data_parallel", 1)]
mr = json.load(open(R("mapreduce_metrics.json")))
gpu = {v: json.load(open(R("gpu", "results", f"kernel_metrics_{v}.json"))) for v in ("naive", "optimized", "async")}
gpu_log = open(R("gpu", "results", "kaggle_output.txt"), encoding="utf-8").read()
timings = open(R("cloud_edge", "timings.txt")).read()
edge = [float(x) for x in re.findall(r"in ([\d.]+) s compute", timings)]
edge_t, cloud_t = sum(edge[:3]) / 3, sum(edge[3:6]) / 3
xfer = [float(x) for x in re.findall(r"transfer_seconds=([\d.]+)", timings)]
xfer_t = sum(xfer) / len(xfer)

# election screenshots: the log as it stood at the kill, and the recovery after it
log = open(R("election_log.txt")).read().splitlines()
k = next(i for i, l in enumerate(log) if "KILLED" in l)
rec = next(i for i, l in enumerate(log) if "RECOVERED" in l)
before = shot("election_before_kill", "\n".join(mark(l) for l in log[k - 14:k + 1]))
after_lines = [l for l in log[k:rec + 1] if any(s in l for s in ("KILLED", "missed", "FAILURE", "ELECTION to node4",
               "ELECTED", "COORDINATOR to node", "RECV COORDINATOR", "RECOVERED"))]
after = shot("election_after_kill", "\n".join(mark(l) for l in after_lines))
ts = lambda l: float(l[17:23])  # seconds field of the ISO timestamp
detect = ts(next(l for l in log[k:] if "FAILURE DETECTED" in l)) - ts(log[k])
elected = ts(next(l for l in log[k:] if "ELECTED" in l)) - ts(log[k])
recovered = float(re.search(r"([\d.]+) s after the kill", log[rec]).group(1))

# GPU profiler/compiler evidence screenshot from the real Kaggle output
keep = [l for l in gpu_log.splitlines() if re.search(
    r"Compiling entry|Used \d+ registers|verify vs CPU|overlap saved|wrote kernel_metrics|"
    r"\[CUDA memcpy (Host|Device)-to-(Host|Device)\]\s*$|blur_shared\(const", l)][:14]
gpu_shot = shot("gpu_profiler_evidence", "\n".join(mark(l.rstrip()[:150]) for l in keep), width=1150)


# ---------------- diagrams (inline SVG) ----------------
def box(x, y, w, h, text, fill="#eef3fb"):
    lines = text.split("|")
    tspans = "".join(f'<tspan x="{x + w / 2}" dy="{0 if i == 0 else 13}">{html.escape(s)}</tspan>'
                     for i, s in enumerate(lines))
    return (f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="5" fill="{fill}" stroke="#345"/>'
            f'<text x="{x + w / 2}" y="{y + h / 2 - 6 * (len(lines) - 1) + 4}" text-anchor="middle" '
            f'font-size="11">{tspans}</text>')


def arrow(x1, y1, x2, y2, label=""):
    lab = f'<text x="{(x1 + x2) / 2}" y="{(y1 + y2) / 2 - 4}" text-anchor="middle" font-size="9" fill="#555">{label}</text>' if label else ""
    return f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="#345" marker-end="url(#a)"/>{lab}'


def svg(w, h, body):
    return (f'<svg viewBox="0 0 {w} {h}" width="100%" xmlns="http://www.w3.org/2000/svg" font-family="Segoe UI,Arial">'
            '<defs><marker id="a" markerWidth="8" markerHeight="8" refX="7" refY="3" orient="auto">'
            '<path d="M0,0 L7,3 L0,6 z" fill="#345"/></marker></defs>' + body + "</svg>")


d_pipe = svg(760, 250,
    # data parallel
    '<text x="5" y="14" font-size="12" font-weight="bold">(1) Data parallel / (3) threaded: same layout, Pool vs ThreadPool</text>'
    + box(5, 30, 80, 70, "log.txt|byte ranges")
    + "".join(box(130, 22 + i * 21, 260, 18, f"worker {i}: Parse → Filter → Aggregate", "#e6f4ea") for i in range(4))
    + "".join(arrow(85, 65, 130, 31 + i * 21) for i in range(4))
    + box(440, 40, 110, 50, "root: merge|N partials")
    + "".join(arrow(390, 31 + i * 21, 440, 65) for i in range(4))
    + box(600, 40, 150, 50, "summary_<mode>.json|results.csv")
    + arrow(550, 65, 600, 65)
    # pipeline
    + '<text x="5" y="140" font-size="12" font-weight="bold">(2) Task/pipeline parallel: one process per stage, bounded queues (20 000-line chunks)</text>'
    + box(5, 160, 80, 50, "log.txt")
    + box(120, 160, 120, 50, "P1: Parse|chunk i+2", "#fdf0e0")
    + box(300, 160, 120, 50, "P2: Filter/bucket|chunk i+1", "#fdf0e0")
    + box(480, 160, 120, 50, "P3: Aggregate|chunk i", "#fdf0e0")
    + box(640, 160, 110, 50, "summary_|pipeline.json")
    + arrow(85, 185, 120, 185) + arrow(240, 185, 300, 185, "Queue(8)") + arrow(420, 185, 480, 185, "Queue(8)")
    + arrow(600, 185, 640, 185, "result"))

nodes = [(90, 60), (250, 30), (410, 60), (330, 150), (170, 150)]
d_elec = svg(760, 210,
    "".join(f'<line x1="{a[0]}" y1="{a[1]}" x2="{b[0]}" y2="{b[1]}" stroke="#bbb" stroke-dasharray="3"/>'
            for i, a in enumerate(nodes) for b in nodes[i + 1:])
    + "".join(f'<circle cx="{x}" cy="{y}" r="26" fill="{"#fde2e2" if i == 4 else "#e6f4ea"}" stroke="#345"/>'
              f'<text x="{x}" y="{y - 2}" text-anchor="middle" font-size="11" font-weight="bold">node{i}</text>'
              f'<text x="{x}" y="{y + 11}" text-anchor="middle" font-size="9">:{9000 + i}</text>'
              for i, (x, y) in enumerate(nodes))
    + '<text x="190" y="200" font-size="10" fill="#555">XML-RPC over TCP, full mesh; node4 = initial leader</text>'
    + box(500, 15, 255, 185,
          "Every 1 s: heartbeat(leader)|3 misses → ELECTION to higher ids|higher alive node → OK, takes over|"
          "no OK in 0.5 s → I am leader|→ COORDINATOR to all|OK but no COORDINATOR in 3 s|→ restart election|"
          "every message → election_log.txt", "#fff"))

d_gpu = svg(760, 210,
    '<text x="5" y="14" font-size="12" font-weight="bold">4096×4096 image → grid 128×256 blocks of 32×16 threads (1 thread = 1 output pixel)</text>'
    + "".join(f'<rect x="{10 + c * 22}" y="{30 + r * 22}" width="20" height="20" fill="{"#cfe2ff" if (r, c) == (2, 3) else "#f2f2f2"}" stroke="#999"/>'
              for r in range(7) for c in range(11))
    + '<text x="10" y="200" font-size="10" fill="#555" dy="4">grid of blocks (highlighted: one block)</text>'
    + arrow(100, 85, 290, 85)
    + '<rect x="290" y="30" width="200" height="140" fill="#fff3cd" stroke="#345"/>'
    + '<rect x="305" y="45" width="170" height="110" fill="#cfe2ff" stroke="#345"/>'
    + '<text x="390" y="95" text-anchor="middle" font-size="11">32×16 outputs</text>'
    + '<text x="390" y="110" text-anchor="middle" font-size="10">(one per thread)</text>'
    + '<text x="390" y="185" text-anchor="middle" font-size="10">shared tile 36×20 = block + 2-pixel halo</text>'
    + box(520, 30, 230, 45, "naive: 25 global reads/thread")
    + box(520, 85, 230, 45, "optimized: tile loaded once (coalesced),|row sums + column sums in shared mem")
    + box(520, 140, 230, 45, "async: 4 bands × 4 streams|H2D(b) ‖ kernel(b-1) ‖ D2H(b-2)"))

d_spark = svg(760, 170,
    box(10, 55, 110, 50, "log.txt|(37 MiB)")
    + box(170, 50, 150, 60, "Driver: spark_job.py|textFile(8 partitions)")
    + box(380, 15, 170, 55, "Master :7077 / UI :8080|(standalone, own JVM)")
    + box(380, 100, 170, 55, "Worker 1 (1 core, 1 GiB)|executor 0: map tasks", "#e6f4ea")
    + box(580, 100, 170, 55, "Worker 2 (1 core, 1 GiB)|executor 1: map tasks", "#e6f4ea")
    + box(580, 15, 170, 55, "reduceByKey (shuffle)|→ top-20 → metrics.json")
    + arrow(120, 80, 170, 80) + arrow(320, 70, 380, 45, "register") + arrow(320, 90, 380, 125, "tasks")
    + arrow(465, 70, 465, 100) + arrow(550, 127, 580, 127) + arrow(665, 100, 665, 70) + '<text x="672" y="89" font-size="9" fill="#555">shuffle</text>')

# ---------------- tables ----------------
def table(head, body):
    th = "".join(f"<th>{h}</th>" for h in head)
    tr = "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in body)
    return f"<table><tr>{th}</tr>{tr}</table>"


part1 = table(["workers", "data_parallel (s)", "speedup", "efficiency", "threaded (s)", "speedup"],
              [[n, f"{t[('data_parallel', n)]:.3f}", f"{base / t[('data_parallel', n)]:.2f}×",
                f"{base / t[('data_parallel', n)] / n:.0%}", f"{t[('threaded', n)]:.3f}",
                f"{base / t[('threaded', n)]:.2f}×"] for n in (1, 2, 4, 8)])
pipe_t = t[("pipeline", 3)]
s = summaries["data_parallel"]
gtab = table(["version", "kernel_ms", "speedup_vs_naive", "async_ms (incl. transfers)"],
             [[v, f"{gpu[v]['kernel_ms']:.3f}", f"{gpu[v]['speedup_vs_naive']:.2f}×",
               f"{gpu[v]['async_ms']:.3f}" if "async_ms" in gpu[v] else "—"] for v in gpu])
overlap = re.search(r"serial \(1 stream\) total: ([\d.]+) ms \| async \(4 streams\) total: ([\d.]+) ms \| overlap saved ([\d.]+)%", gpu_log)
mrt = {r["workers"]: r for r in mr}

CAP = """When a partition cuts the leader off from the rest of the cluster, this design chooses
<b>Availability (with Partition tolerance) over Consistency</b> — an AP design. The majority side
misses three heartbeats, runs the Bully algorithm among the nodes it can still reach and elects its
highest reachable node within about five seconds, so it always has a leader that can start the
Part-I pipeline. But the old leader is not dead; it simply cannot be heard. It still believes it is
leader and, if any client or node can still reach it, it will also kick off pipelines. For the length
of the partition the system has two leaders (“split brain”), and the two halves can do conflicting
work. When the partition heals, the higher-ID node wins the next election and the state from the
other side has to be thrown away or reconciled. Nothing in the protocol prevents this: Bully counts
only “who answered me”, never “how many of us agree”. To favour Consistency instead (CP), leadership
must require a <b>majority quorum</b>: a node becomes leader only after ⌊n/2⌋+1 = 3 of the 5 nodes
vote for it, and a leader that cannot reach a majority within its lease period must step down.
Terms attached to every command, as in Raft, let followers reject a stale leader. The price is availability: a minority side, or any partition where no side holds three
nodes, has no leader at all and stops serving until the network is repaired."""

PARADIGM = """The GPU blur (Part III) and the MapReduce job (Part V) are both data-parallel: the same
operation is applied to many independent pieces of data. They differ in grain and scale.
The GPU runs ~16.7 million very small, tightly coupled tasks (one thread per pixel) in lock-step
warps over a single device memory. Neighbouring threads share data through on-chip shared memory and
synchronise in microseconds, so the whole 4096×4096 blur takes milliseconds. This suits regular,
arithmetic-dense work on data that fits in GPU memory: image filters, stencils, matrix products,
neural networks. MapReduce runs a few coarse tasks (here 8 map tasks over 37 MiB) on separate machines
connected only by a network. It has no shared memory: the only communication is the
sort/shuffle between map and reduce, it re-runs failed tasks, and it reads data where it is stored.
That suits huge, irregular, I/O-bound jobs over data much larger than one machine (log analysis,
indexing, ETL). Neither replaces the other. A 5×5 stencil through MapReduce would have to send every
pixel's neighbourhood through a disk-and-network shuffle, costing seconds of overhead for milliseconds
of maths. Our 3.1 s Spark run is almost entirely such overhead. Counting paths in terabytes of logs on a
GPU fails the other way: the data does not fit in device memory, string parsing diverges across
warps, and one GPU gives no fault tolerance or data locality."""

words = lambda s: len(re.sub(r"<[^>]+>", "", s).split())
assert 150 <= words(CAP) <= 250 and 150 <= words(PARADIGM) <= 250, (words(CAP), words(PARADIGM))

doc = f"""<!DOCTYPE html><html><head><meta charset="utf-8"><title>{ROLL} - PDC Assignment 3 &amp; 4</title><style>
@page {{ size: A4; margin: 14mm 15mm; }}
body {{ font: 10.3pt/1.4 "Segoe UI", Arial, sans-serif; color: #1a1a1a; }}
h1 {{ font-size: 17pt; margin: 0 0 2px; }} h2 {{ font-size: 13pt; border-bottom: 2px solid #345; padding-bottom: 2px; margin: 16px 0 6px; break-after: avoid; }}
h3 {{ font-size: 10.8pt; margin: 10px 0 4px; break-after: avoid; }}
table {{ break-inside: avoid; border-collapse: collapse; margin: 4px 0 8px; font-size: 9.5pt; }} td, th {{ border: 1px solid #bbb; padding: 3px 8px; text-align: right; }}
th {{ background: #eef3fb; }} td:first-child, th:first-child {{ text-align: left; }}
.meta {{ color: #555; font-size: 9.5pt; }} .fig {{ break-inside: avoid; margin: 6px 0; }} .cap {{ font-size: 8.8pt; color: #555; }}
.two {{ display: flex; gap: 12px; align-items: flex-start; }} .two > * {{ flex: 1; }} p {{ margin: 4px 0 6px; }}
.disc {{ text-align: justify; }} code {{ font-size: 9pt; background: #f3f3f3; padding: 0 3px; }}
</style></head><body>
<h1>CSC334 Parallel &amp; Distributed Computing — Asg 3 &amp; 4</h1>
<div class="meta">Roll: <b>{ROLL}</b> · BCS-8 · Instructor: Anum Zehra · Code: github.com/kzari898/pdc-a234-sp23-bcs-057 ·
Edge PC: 8 logical CPUs (Intel), Windows 11, Python 3.12</div>

<h2>1. Architecture</h2>
<div class="fig">{d_pipe}<div class="cap">Fig 1. Part I pipeline, all three versions. All three produce identical results:
total_lines {s['total_lines']:,}, status {s['status_counts']}, top IP {s['top_ip']} ({s['top_ip_requests']} requests).</div></div>
<div class="fig">{d_elec}<div class="cap">Fig 2. Part II: 5 node processes, Bully election over Python <code>xmlrpc</code>. XML-RPC was
chosen because it is in the standard library, its calls are blocking request/reply (a natural fit for ELECTION→OK), and a 0.5 s socket
timeout turns "no reply" into "node is down".</div></div>
<div class="fig">{d_gpu}<div class="cap">Fig 3. Part III thread/block layout (CUDA, Tesla T4, sm_75).</div></div>
<div class="fig">{d_spark}<div class="cap">Fig 4. Part V: Spark standalone cluster (Option B): master + 2 worker processes, each with its own JVM,
on one 4-core Linux host. <code>spark.cores.max</code>=1 uses one worker, =2 uses both.</div></div>

<h2>2. Speedup</h2>
<div class="two"><div>
<h3>Part I — data parallelism (multiprocessing.Pool, N byte-range chunks)</h3>{part1}
<p>Speedup is sub-linear but improves with N: 8 workers give {base / t[('data_parallel', 8)]:.2f}×. The limits are the serial
work on the root (splitting, then merging 2 000-IP dictionaries), pickling partial results back to the parent, and disk reads.
Timing starts once the pool's processes are up, because Windows <code>spawn</code> start-up (~0.1 s per process) is not part
of the workload.</p></div>
<div>{img('speedup.png')}</div></div>
<h3>Part I — task/pipeline parallelism</h3>
<p>Three processes (Parse → Filter → Aggregate) linked by bounded queues, 20 000-line chunks. Throughput:
<b>{500000 / pipe_t:,.0f} lines/s</b> ({pipe_t:.3f} s), against <b>{500000 / base:,.0f} lines/s</b> for the
single-process baseline ({base / pipe_t:.2f}×). The stages really do overlap: while P3 aggregates chunk i, P2 filters chunk i+1
and P1 parses chunk i+2. But a pipeline can go no faster than its slowest stage. Measured sequentially, Parse takes 66% of the time
(0.48 s), Filter 17% and Aggregate 18%, so even a perfect 3-stage pipeline is capped at 1/0.66 ≈ 1.5×. Pickling every chunk
twice between processes eats most of what is left. Data parallelism scales with N; a pipeline is capped by its slowest stage.</p>
<h3>Part I — threading vs multiprocessing (GIL)</h3>
<p>The threaded version is the same code with <code>ThreadPool</code> instead of <code>Pool</code>. It stays flat at
{min(t[('threaded', n)] for n in (1, 2, 4, 8)):.2f}–{max(t[('threaded', n)] for n in (1, 2, 4, 8)):.2f} s for every N. In CPython,
the <b>Global Interpreter Lock</b> lets only one thread run Python bytecode at a time. Regex matching, tuple building and
dictionary updates all hold the GIL, so 8 threads take turns on one core. They add switching overhead but no parallel
work. Each process in <code>Pool</code> has its own interpreter and its own GIL, so those processes really run on separate
cores. Threads help only when work releases the GIL (I/O, or C extensions such as NumPy); this workload is CPU-bound Python.</p>
<h3>Part III — GPU kernels (Kaggle, Tesla T4, 4096×4096, mean of 20 runs)</h3>
<div class="two"><div>{gtab}
<p>All three outputs match a CPU reference pixel for pixel. The optimized kernel loads each 36×20 tile once with coalesced
32-byte reads, then does a 5-wide row sum and a 5-tall column sum in shared memory: 10 shared-memory reads per pixel
instead of 25 global reads. The async version moves 4 bands on 4 streams with pinned memory: the same work with no
overlap takes {overlap.group(1) if overlap else '?'} ms and with overlap {overlap.group(2) if overlap else '?'} ms
(<b>{overlap.group(3) if overlap else '?'}%</b> saved).</p></div>
</div><div class="fig">{img(gpu_shot)}<div class="cap">Fig 5. Compiler (<code>nvcc -Xptxas -v</code>) and profiler output from Kaggle:
<code>blur_shared</code> uses shared memory (smem bytes); the naive kernel uses none. nsys rows: the band kernel and the 4 MiB band copies it overlaps.</div></div>
<div class="fig">{img('gpu/results/async_timeline.png', '92%')}<div class="cap">Fig 6. Nsight Systems trace of one async.cu run on the T4
(drawn from the nsys SQLite export by gpu/plot_timeline.py): while band 2 runs its kernel, band 3 is copied in and band 1 copied out.</div></div>

<h2>3. Fault Tolerance</h2>
<div class="fig">{img(before)}<div class="cap">Fig 7. election_log.txt just before the kill: node4 is the agreed leader; the TEST line records the hard kill
(TerminateProcess, the Windows equivalent of kill -9).</div></div>
<div class="fig">{img(after)}<div class="cap">Fig 8. election_log.txt after the kill (election messages filtered for space; the full log is in the repo).
<b>Detection: {detect:.2f} s</b> after the kill (3 missed 1 s heartbeats). New leader node3 (the highest alive ID) declared at
+{elected:.2f} s. All 4 survivors agreed at <b>+{recovered:.2f} s</b>, under the 10 s limit, with no restarts. A second kill (node3)
recovered in {float(re.findall(r"([\d.]+) s after the kill", chr(10).join(log))[1]):.2f} s, converging on node2.</div></div>

<h2>4. Cloud vs. Edge</h2>
{table(["", "edge (this PC)", "cloud (GitHub Codespace, Azure)"],
       [["CPU", "8 logical CPUs, Intel (laptop)", "4 vCPU AMD EPYC 7763, 16 GiB"],
        ["blur compute (mean of 3)", f"{edge_t:.3f} s", f"{cloud_t:.3f} s"],
        ["copy 16 MiB image to the cloud (mean of 3)", "0 s", f"{xfer_t:.2f} s"],
        ["total time to a result", f"{edge_t:.2f} s", f"{xfer_t + cloud_t:.2f} s"]])}
<p>The program is the sequential NumPy 5×5 box blur (same maths as Part III), on the same 4096×4096 image. The cloud machine
was a GitHub Codespace, a Linux environment on Azure reached over SSH (<code>gh codespace ssh</code>), and the upload used
<code>gh codespace cp</code> (scp over the same tunnel). It runs as a dev container on an Azure VM rather than a bare free-tier
VM, which is a deviation from the brief. The compute and transfer measurements are unaffected.</p>
<p class="disc">The cloud's server CPU (EPYC, wide AVX2, high memory bandwidth) ran the blur {edge_t / cloud_t:.1f}× faster.
This is the IaaS promise: rent better hardware by the hour, with no hardware to buy, scaled on demand. But
the edge run needs no data movement, while the cloud run first had to upload 16 MiB over a home connection, which took
{xfer_t:.1f} s, about {xfer_t / cloud_t:.0f}× the cloud's compute time. End to end the edge finished
{(xfer_t + cloud_t) / edge_t:.0f}× sooner. The cloud wins only when compute per byte is high, or when the data already lives in the
cloud: a long simulation, model training, or a job that needs more cores or memory than the edge device has. In the fog/edge model,
work that is light per byte, latency-sensitive, or privacy-sensitive stays near where the data is produced: filtering camera
frames, sensor smoothing, real-time control, anomaly detection. Only small results or summaries go up to the cloud. A blur on a
locally captured image is exactly such an edge workload.</p>

<h2>5. MapReduce Scaling</h2>
<div class="two"><div>
{table(["workers (executors)", "elapsed (s)", "top path", "count"],
       [[w, f"{mrt[w]['elapsed_seconds']:.3f}", mrt[w]["top_path"], f"{mrt[w]['top_count']:,}"] for w in sorted(mrt)])}
<p>PySpark RDD job: <code>flatMap</code> → (path, 1), <code>reduceByKey(+)</code>, <code>takeOrdered(20)</code>. The equivalent Hadoop Streaming
<code>mapper.py</code>/<code>reducer.py</code> pair gives the same counts. The log has only 8 distinct paths, so the top-20 list has
8 rows, led by /about ({mrt[1]['top_count']:,}).
Two workers are only {(mrt[1]['elapsed_seconds'] / mrt[2]['elapsed_seconds'] - 1) * 100:.0f}% faster. Measured separately, the actual
read+regex work is about 0.5 s; the rest is fixed cost that a second worker cannot reduce: task scheduling (~60 ms per task),
starting Python workers, and the shuffle. With 37 MiB the job is too small for parallel speedup to show.</p></div></div>
<div class="fig">{img('screenshots/spark_master_2workers.png', '90%')}<div class="cap">Fig 9. Spark master UI during the 2-worker run: 2 workers ALIVE,
each with 1 core used by the running app.</div></div>
<div class="fig">{img('screenshots/spark_executors_2workers.png', '85%')}<div class="cap">Fig 10. Executors page of the same app: tasks
split evenly (16 + 16) across the two workers' executors, and the input split 18.8 MiB / 18.6 MiB.</div></div>

<h2>6. Discussions</h2>
<h3>CAP theorem and the election design ({words(CAP)} words)</h3><p class="disc">{CAP}</p>
<h3>GPU data-parallelism vs MapReduce ({words(PARADIGM)} words)</h3><p class="disc">{PARADIGM}</p>
</body></html>"""

out_html = R("report", f"{ROLL}.html")
open(out_html, "w", encoding="utf-8").write(doc)
subprocess.run([EDGE, "--headless=new", "--disable-gpu", "--no-pdf-header-footer",
                f"--print-to-pdf={R('report', ROLL + '.pdf')}", "file:///" + out_html.replace("\\", "/")],
               check=True, capture_output=True)
print("wrote", R("report", ROLL + ".pdf"))
