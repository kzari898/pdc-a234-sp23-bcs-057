"""Part IV - CPU-only sequential 5x5 box blur (same maths as gpu/), run on the edge PC and on a cloud VM.
Usage: python3 blur_cpu.py image.raw [out.raw]     (needs numpy)"""
import sys, time
import numpy as np

R = 2
src = sys.argv[1]
data = np.fromfile(src, dtype=np.uint8)
n = int(round(len(data) ** 0.5))
assert n * n == len(data), "image must be square"

t0 = time.perf_counter()
p = np.pad(data.reshape(n, n).astype(np.int32), R, mode="edge")  # clamp-to-edge, like the GPU kernels
s = sum(p[R + dy:R + dy + n, R + dx:R + dx + n] for dy in range(-R, R + 1) for dx in range(-R, R + 1))
out = ((s + 12) // 25).astype(np.uint8)
compute = time.perf_counter() - t0

if len(sys.argv) > 2:
    out.tofile(sys.argv[2])
print(f"blurred {n}x{n} in {compute:.3f} s compute (checksum {int(out.sum())})")
