#!/bin/sh
# Test run, CPU side. Started only after LOCK.md.
cd ~/staffing-forecast
while pgrep -f "[c]pu_queue.sh" >/dev/null; do sleep 20; done
export THREADS=16 ALL=1
G=".venv/bin/python src/run_gbm.py"; F=results/forecasts/test
need() { for f in "$@"; do until [ -f "$F/$f.npz" ]; do sleep 30; done; done; sleep 20; }
# trees (no pretrained model)
ATTR=1 CALIB=spread TAG=trees MIN_ORIGIN=2021Q2 TARGETS=census $G quarterly test
ATTR=1 CALIB=spread TAG=trees TARGETS=hprd $G quarterly test
ATTR=1 TAG=trees TARGETS=ctr_share $G quarterly test
# final (stacked)
need quarterly__ctr_share__chronos-3-tiny-all quarterly__ctr_share__chronos-3-mini-qdaily-all
export STACK=chronos-3-tiny,chronos-3-mini-qdaily
ATTR=1 CALIB=spread TAG=final MIN_ORIGIN=2021Q2 TARGETS=census $G quarterly test
ATTR=1 CALIB=spread TAG=final TARGETS=hprd $G quarterly test
ATTR=1 TAG=final TARGETS=ctr_share $G quarterly test
need daily__total_hrs__chronos-3-mini-all
STACK=chronos-3-mini CALIB=spread TAG=final TRAIN_FRAC=0.15 $G daily test
STACK= CALIB=spread TAG=trees TRAIN_FRAC=0.15 $G daily test
unset ALL STACK
.venv/bin/python src/run_zeroshot.py naive test --all
.venv/bin/python src/run_zeroshot.py naive test
.venv/bin/python src/run_stats.py test
