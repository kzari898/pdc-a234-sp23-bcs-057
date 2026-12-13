#!/usr/bin/env bash
# Part IV timings: edge run, data-transfer time, cloud run. Appends everything to cloud_edge/timings.txt.
# Usage (run from the repo root):
#   bash cloud_edge/run_both.sh vm <ssh-key.pem> <user@vm-public-ip>   # IaaS VM over plain ssh/scp
#   bash cloud_edge/run_both.sh codespace <codespace-name>             # GitHub Codespace over gh ssh/cp
set -euo pipefail
OUT=cloud_edge/timings.txt
GH=${GH:-gh}
case ${1:-} in
  vm)        KEY=$2; VM=$3; TARGET=$VM
             remote() { ssh -i "$KEY" -o StrictHostKeyChecking=accept-new "$VM" "$1"; }
             upload() { scp -i "$KEY" -o StrictHostKeyChecking=accept-new "$@" "$VM":/tmp/ce/; } ;;
  codespace) CS=$2; TARGET="codespace $CS"
             remote() { "$GH" codespace ssh -c "$CS" -- "$1"; }
             upload() { "$GH" codespace cp -c "$CS" "$@" remote:/tmp/ce/; } ;;
  *) echo "usage: see the header of $0"; exit 1 ;;
esac
[ -f image.raw ] || python gen_image.py SP23-BCS-057 image.raw

{
  echo "=== $(date -Is)  edge = $(hostname), cloud = $TARGET"
  echo "--- EDGE machine"
  python -c "import os, platform; print(os.cpu_count(), 'logical CPUs,', platform.processor())"
  echo "--- EDGE run (x3)"
  for i in 1 2 3; do python cloud_edge/blur_cpu.py image.raw; done
  remote 'rm -rf /tmp/ce && mkdir -p /tmp/ce'
  echo "--- TRANSFER: image.raw ($(wc -c < image.raw) bytes) + blur_cpu.py to the cloud (x3)"
  for i in 1 2 3; do
    start=$EPOCHREALTIME
    upload image.raw cloud_edge/blur_cpu.py
    awk -v a="$start" -v b="$EPOCHREALTIME" 'BEGIN{printf "transfer_seconds=%.3f\n", b-a}'
  done
  echo "--- CLOUD machine"
  remote 'python3 -c "import numpy" 2>/dev/null || sudo apt-get install -y -qq python3-numpy >/dev/null; nproc; lscpu | grep "Model name"; free -h | head -2'
  echo "--- CLOUD run (x3)"
  remote 'cd /tmp/ce && for i in 1 2 3; do python3 blur_cpu.py image.raw; done'
} 2>&1 | tee -a "$OUT"
