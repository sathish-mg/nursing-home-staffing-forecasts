#!/bin/sh
cd "$(dirname "$0")/.."
while pgrep -f clean_gpu_test.sh >/dev/null; do sleep 10; done
.venv/bin/python src/run_zeroshot.py amazon/chronos-3-tiny test --all --tasks quarterly --targets hprd --qdaily --tag chronos-3-tiny-qdaily
echo CLEAN TEST2 DONE
