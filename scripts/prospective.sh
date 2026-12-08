#!/bin/sh
# Prospective round, origin 2026Q2. Settings as LOCK.md; see src/prospective.py.
cd ~/staffing-forecast
P=".venv/bin/python src/prospective.py"
$P zeroshot amazon/chronos-3-mini --all --qdaily --tag chronos-3-mini-qdaily
$P zeroshot amazon/chronos-3-mini --all
$P model trees
$P model final
cd results/forecasts/prospective && sha256sum *.npz > SHA256SUMS && echo PROSPECTIVE DONE
