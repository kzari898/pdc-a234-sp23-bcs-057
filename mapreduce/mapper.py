#!/usr/bin/env python3
# mapper.py - emits (path, 1) for every request line (adapted from the Appendix C starter)
import sys, re
PATTERN = re.compile(r'"[A-Z]+ (\S+) HTTP')  # any method, not just GET; gen_log.py only emits GET
for line in sys.stdin:
    m = PATTERN.search(line)
    if m:
        print(f"{m.group(1)}\t1")
