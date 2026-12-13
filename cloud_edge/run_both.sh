#!/usr/bin/env bash
# Part IV timings: edge run, scp transfer time, cloud run. Appends everything to timings.txt.
# Usage: bash cloud_edge/run_both.sh <ssh-key.pem> <user@vm-public-ip>     (run from the repo root)
set -euo pipefail
KEY=$1; VM=$2; OUT=cloud_edge/timings.txt
SSH="ssh -i $KEY -o StrictHostKeyChecking=accept-new"
[ -f image.raw ] || python gen_image.py SP23-BCS-057 image.raw

{
  echo "=== $(date -Is)  edge = $(hostname), cloud = $VM"
  echo "--- EDGE run (x3)"
  for i in 1 2 3; do python cloud_edge/blur_cpu.py image.raw; done
  echo "--- TRANSFER: scp image.raw ($(wc -c < image.raw) bytes) + program to the VM"
  start=$EPOCHREALTIME
  scp -i "$KEY" -o StrictHostKeyChecking=accept-new image.raw cloud_edge/blur_cpu.py "$VM":~/
  awk -v a="$start" -v b="$EPOCHREALTIME" 'BEGIN{printf "transfer_seconds=%.3f\n", b-a}'
  echo "--- CLOUD machine"
  $SSH "$VM" 'python3 -c "import numpy" 2>/dev/null || sudo apt-get install -y -qq python3-numpy >/dev/null; nproc; lscpu | grep "Model name"; free -h | head -2'
  echo "--- CLOUD run (x3)"
  $SSH "$VM" 'for i in 1 2 3; do python3 blur_cpu.py image.raw; done'
} 2>&1 | tee -a "$OUT"
