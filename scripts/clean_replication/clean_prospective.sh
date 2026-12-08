#!/bin/sh
cd "$(dirname "$0")/.."
until grep -q "CLEAN ANALYSES DONE" logs/clean_analyses.log 2>/dev/null; do sleep 20; done
mkdir -p results/prospective_v2
mv results/forecasts/prospective results/prospective_v1_copy && mkdir results/forecasts/prospective
cp results/prospective_v1_copy/quarterly__*__chronos-3-*.npz results/forecasts/prospective/
.venv/bin/python src/prospective.py model final > logs/c_prospective.log 2>&1
cp results/prospective_v1_copy/quarterly__*__trees-all.npz results/forecasts/prospective/
cd results/forecasts/prospective && sha256sum *.npz > SHA256SUMS && echo PROSPECTIVE V2 DONE
