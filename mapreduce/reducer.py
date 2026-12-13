#!/usr/bin/env python3
# reducer.py - sums counts per path and prints the top 20 (run with ONE reduce task so the top 20 is global)
import sys
from collections import defaultdict
counts = defaultdict(int)
for line in sys.stdin:
    parts = line.rstrip("\r\n").split("\t")
    if len(parts) == 2 and parts[1].isdigit():  # skip blank/garbled lines instead of crashing the task
        counts[parts[0]] += int(parts[1])
for path, c in sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))[:20]:
    print(f"{path}\t{c}")
