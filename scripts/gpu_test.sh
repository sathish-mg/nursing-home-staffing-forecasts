#!/bin/sh
# Test run, GPU side. Started only after LOCK.md. One pass; nothing is rerun with changed settings.
cd ~/staffing-forecast
Z=".venv/bin/python src/run_zeroshot.py"
# every facility: stacking inputs and references
$Z amazon/chronos-3-tiny test --all --tasks quarterly
$Z amazon/chronos-3-mini test --all --tasks quarterly --qdaily --tag chronos-3-mini-qdaily
$Z amazon/chronos-3-mini test --all
$Z amazon/chronos-3-tiny test --all --tasks daily
$Z amazon/chronos-3-base test --all --tasks daily --targets census
# 2,000-facility sample: full baseline table
$Z amazon/chronos-3-tiny test
$Z amazon/chronos-3-mini test
$Z amazon/chronos-3-tiny test --tasks quarterly --qdaily --tag chronos-3-tiny-qdaily
$Z amazon/chronos-3-mini test --tasks quarterly --qdaily --tag chronos-3-mini-qdaily
$Z amazon/chronos-3-small test
$Z amazon/chronos-2 test
.venv-tfm/bin/python src/run_timesfm.py test
$Z amazon/chronos-3-base test
# the long ones last
$Z amazon/chronos-3-large test --all --tasks daily --targets total_hrs
$Z amazon/chronos-3-large test
