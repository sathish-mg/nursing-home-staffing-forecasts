#!/bin/sh
# Resume after the machine went down at 2026-12-08 01:46 UTC. Same commands and settings as gpu_test.sh / cpu_test.sh;
# only the jobs that had not finished are run. Nothing else changes.
cd ~/staffing-forecast
Z=".venv/bin/python src/run_zeroshot.py"
( .venv/bin/python src/run_stats.py test ) >> logs/test/cpu.log 2>&1 &
{
.venv-tfm/bin/python src/run_timesfm.py test --tasks quarterly
$Z amazon/chronos-3-base test
$Z amazon/chronos-3-large test --all --tasks daily --targets total_hrs
$Z amazon/chronos-3-large test
} >> logs/test/gpu.log 2>&1
wait
echo RESUME DONE >> logs/test/gpu.log
