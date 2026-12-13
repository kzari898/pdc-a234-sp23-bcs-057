"""Speedup table + plot from results.csv (data_parallel vs threaded, pipeline as a point). Writes speedup.png."""
import csv, os
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
rows = list(csv.DictReader(open(os.path.join(ROOT, "results.csv"))))
latest = {(r["mode"], int(r["num_workers"])): float(r["elapsed_seconds"]) for r in rows}  # last run wins
base = latest[("data_parallel", 1)]

print(f"{'mode':<14}{'workers':>8}{'seconds':>10}{'speedup':>10}")
for (mode, n), t in sorted(latest.items()):
    print(f"{mode:<14}{n:>8}{t:>10.3f}{base / t:>10.2f}")

fig, ax = plt.subplots(figsize=(6, 4))
for mode, style in (("data_parallel", "o-"), ("threaded", "s--")):
    ns = sorted(n for m, n in latest if m == mode)
    ax.plot(ns, [base / latest[(mode, n)] for n in ns], style, label=mode)
ax.plot([1, 8], [1, 8], ":", color="gray", label="ideal (linear)")
if ("pipeline", 3) in latest:
    ax.plot(3, base / latest[("pipeline", 3)], "^", ms=9, label="pipeline (3 stages)")
ax.set(xlabel="workers", ylabel="speedup vs 1-process baseline", xticks=[1, 2, 4, 8],
       title="Part I: 500k-line log pipeline")
ax.legend()
ax.grid(alpha=0.3)
fig.tight_layout()
fig.savefig(os.path.join(ROOT, "speedup.png"), dpi=150)
print("wrote speedup.png")
