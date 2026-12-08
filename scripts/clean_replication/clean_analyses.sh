#!/bin/sh
cd "$(dirname "$0")/.."
P=.venv/bin/python
$P src/run_zeroshot.py amazon/chronos-3-tiny val --all --tasks quarterly --targets hprd --qdaily --tag chronos-3-tiny-qdaily
$P src/by_horizon.py > logs/c_by_horizon.log 2>&1
$P src/by_quarter.py test > logs/c_by_quarter_test.log 2>&1
$P src/by_quarter.py val > logs/c_by_quarter_val.log 2>&1
$P src/natural_units.py > logs/c_nu.log 2>&1
$P src/natural_units_sample.py > logs/c_nus.log 2>&1
$P src/early_warning.py > logs/c_ew.log 2>&1
$P src/gain_breakdown.py > logs/c_gb.log 2>&1
$P src/score_finetune.py > logs/c_ft.log 2>&1
$P src/ownership.py chronos-3-tiny-all pretest > logs/c_own1.log 2>&1
$P src/ownership.py chronos-3-tiny-all test > logs/c_own2.log 2>&1
$P src/ownership.py chronos-3-tiny-all pretest,test > logs/c_own3.log 2>&1
$P src/ownership.py final-all test > logs/c_own4.log 2>&1
for g in forprofit nonprofit acquisition investment reit pe; do GROUP=$g $P src/ownership.py chronos-3-tiny-all pretest,test > logs/c_own_$g.log 2>&1; done
echo CLEAN ANALYSES DONE
