#!/bin/sh
# Post hoc clean replication (8 Dec 2026): Chronos-3 direct quarterly runs regenerated with cross_learning off.
cd "$(dirname "$0")/.."
Z=".venv/bin/python src/run_zeroshot.py"
for s in train pretest val test; do $Z amazon/chronos-3-tiny $s --all --tasks quarterly --no-cross --tag chronos-3-tiny; done
$Z amazon/chronos-3-mini test --all --tasks quarterly --no-cross --tag chronos-3-mini
for m in tiny mini small base large; do for s in val test; do $Z amazon/chronos-3-$m $s --tasks quarterly --no-cross --tag chronos-3-$m; done; done
echo CLEAN GPU DONE
