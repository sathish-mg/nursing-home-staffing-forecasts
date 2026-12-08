#!/bin/sh
cd "$(dirname "$0")/.."
export THREADS=16 ALL=1 STACK=chronos-3-tiny,chronos-3-mini-qdaily
G=".venv/bin/python src/run_gbm.py"
ATTR=1 CALIB=spread TAG=final MIN_ORIGIN=2021Q2 TARGETS=census $G quarterly val
ATTR=1 CALIB=spread TAG=final TARGETS=hprd $G quarterly val
ATTR=1 TAG=final TARGETS=ctr_share $G quarterly val
echo CLEAN VAL DONE
