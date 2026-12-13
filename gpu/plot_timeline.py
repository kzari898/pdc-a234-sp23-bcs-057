"""Draws the copy/kernel timeline of ONE async.cu iteration from the nsys SQLite export (profiler evidence of overlap).
Usage: python gpu/plot_timeline.py async_prof.sqlite gpu/results/async_timeline.png"""
import sqlite3, sys
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

db = sqlite3.connect(sys.argv[1])
ev = [("kernel", s, e, st) for s, e, st in db.execute("SELECT start, end, streamId FROM CUPTI_ACTIVITY_KIND_KERNEL")]
ev += [("H2D" if k == 1 else "D2H", s, e, st) for s, e, st, k in
       db.execute("SELECT start, end, streamId, copyKind FROM CUPTI_ACTIVITY_KIND_MEMCPY WHERE copyKind IN (1, 2)")]
# async.cu issues exactly one H2D, kernel and D2H per band stream per run(true); those 4 streams have the fewest kernels
# (the default stream also carries the serial and kernel-only runs). Iteration index 1 = the first timed one.
per = {}
for x in ev:
    per.setdefault(x[3], []).append(x)
kcount = {st: sum(1 for x in xs if x[0] == "kernel") for st, xs in per.items()}
band_streams = sorted(kcount, key=kcount.get)[:4]
win = []
for st in band_streams:
    for kind in ("H2D", "kernel", "D2H"):
        win.append(sorted((x for x in per[st] if x[0] == kind), key=lambda x: x[1])[1])
t0, t1 = min(x[1] for x in win), max(x[2] for x in win)
streams = sorted(band_streams, key=lambda st: min(x[1] for x in win if x[3] == st))  # band order = issue order
color = {"H2D": "#4c78a8", "kernel": "#f58518", "D2H": "#54a24b"}
fig, ax = plt.subplots(figsize=(9, 2.6))
for kind, s, e, st in win:
    ax.barh(streams.index(st), (e - s) / 1e6, left=(s - t0) / 1e6, color=color[kind], edgecolor="white")
ax.set_yticks(range(4), [f"stream {i + 1} (band {i + 1})" for i in range(4)])
ax.invert_yaxis()
ax.set_xlabel("ms (nsys trace, Tesla T4)")
ax.set_title(f"async.cu, one iteration: {(t1 - t0) / 1e6:.2f} ms total; copies of one band overlap kernels of another", fontsize=10)
for k, c in color.items():
    ax.barh(0, 0, color=c, label=k)
ax.legend(loc="upper right", fontsize=8, ncol=3)
fig.tight_layout()
fig.savefig(sys.argv[2], dpi=150)
print("wrote", sys.argv[2], f"{(t1 - t0) / 1e6:.3f} ms, {len(win)} ops")
