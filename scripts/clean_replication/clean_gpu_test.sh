#!/bin/sh
cd "$(dirname "$0")/.."
Z=".venv/bin/python src/run_zeroshot.py"
$Z amazon/chronos-3-tiny test --all --tasks quarterly --no-cross --tag chronos-3-tiny
$Z amazon/chronos-3-mini test --all --tasks quarterly --no-cross --tag chronos-3-mini
for m in tiny mini small base large; do $Z amazon/chronos-3-$m test --tasks quarterly --no-cross --tag chronos-3-$m; done
echo CLEAN TEST DONE
