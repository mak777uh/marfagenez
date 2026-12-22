#!/bin/bash
# EXP-2026-4108 v2 confirmatory run (main-exec). Deterministic, no args, no seeds.
set -uo pipefail
export LC_ALL=C
cd /root/f032-run-m1
./core/target/release/exp_f032_capacity > results/experiments/EXP-2026-4108/trace.csv 2> results/experiments/EXP-2026-4108/run-summary.txt
