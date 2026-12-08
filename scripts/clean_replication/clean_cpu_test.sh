#!/bin/sh
cd "$(dirname "$0")/.."
until grep -q "CLEAN TEST2 DONE" logs/clean_gpu_test2.log 2>/dev/null && grep -q "CLEAN VAL DONE" logs/clean_cpu_val.log; do sleep 20; done
export THREADS=16 ALL=1 STACK=chronos-3-tiny,chronos-3-mini-qdaily
G=".venv/bin/python src/run_gbm.py"
ATTR=1 CALIB=spread TAG=final MIN_ORIGIN=2021Q2 TARGETS=census $G quarterly test
ATTR=1 CALIB=spread TAG=final TARGETS=hprd $G quarterly test
ATTR=1 TAG=final TARGETS=ctr_share $G quarterly test
unset STACK
rm -f results/forecasts/test/*nocross*
ALL=1 .venv/bin/python src/score.py test > logs/score_test_all_clean.log 2>&1
ALL= .venv/bin/python src/score.py test > logs/score_test_clean.log 2>&1
echo CLEAN CPU TEST DONE
