#!/bin/bash
# Added analysis B: Chronos-2 fine-tune. Validation grid, then the chosen rate per target on test.
cd ~/staffing-forecast; mkdir -p logs/ft
.venv/bin/python src/run_finetune.py val > logs/ft/val.log 2>&1 || { echo "FT FAILED val" >> logs/ft/val.log; exit 1; }
for t in census hprd ctr_share; do
  lr=$(.venv/bin/python -c "import json; print(json.load(open('results/finetune_val.json'))['chosen']['$t'])")
  .venv/bin/python src/run_finetune.py test --lr $lr --targets $t >> logs/ft/test.log 2>&1 || { echo "FT FAILED test $t" >> logs/ft/test.log; exit 1; }
done
echo "FT DONE $(date -u)" >> logs/ft/test.log
