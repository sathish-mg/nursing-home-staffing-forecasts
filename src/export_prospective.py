"""Write the frozen prospective forecasts as one CSV for the public release (a format change only; the .npz files and their
SHA256SUMS stay the record). Checks the checksums first.
  python src/export_prospective.py   -> release/forecasts-2026Q3/forecasts.csv.gz"""
import gzip, hashlib, os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C

P = os.path.join(C.ROOT, 'results/forecasts/prospective'); OUT = os.path.join(C.ROOT, os.environ.get('OUT', 'release/forecasts-2026Q3')); os.makedirs(OUT, exist_ok=True)
for line in open(os.path.join(P, 'SHA256SUMS')):
    h, f = line.split(); assert hashlib.sha256(open(os.path.join(P, os.path.basename(f.lstrip('*'))), 'rb').read()).hexdigest() == h, f
ccn = np.load(os.path.join(C.ROOT, 'data/panel_ccn.npy')) if os.path.exists(os.path.join(C.ROOT, 'data/panel_ccn.npy')) else C.wide()['ccn']
QUARTER = {1: '2026Q3', 2: '2026Q4', 3: '2027Q1', 4: '2027Q2'}
MODEL = {'final-all': 'ours', 'trees-all': 'ours_without_chronos3', 'chronos-3-tiny-all': 'chronos3_tiny',
         'chronos-3-mini-all': 'chronos3_mini', 'chronos-3-mini-qdaily-all': 'chronos3_mini_from_daily'}
TARGET = {'census': 'avg_daily_residents', 'hprd': 'nurse_hours_per_resident_day', 'ctr_share': 'contract_share_of_nurse_hours'}
with gzip.open(os.path.join(OUT, 'forecasts.csv.gz'), 'wt', compresslevel=9) as w:
    w.write('ccn,target,quarter,horizon,model,' + ','.join(f'q{int(round(q * 100)):02d}' for q in C.Q) + '\n')
    for t, tn in TARGET.items():
        for m, mn in MODEL.items():
            z = np.load(os.path.join(P, f'quarterly__{t}__{m}.npz')); q = np.sort(z['qf'][:, 0, :], -1)
            for it, row in zip(z['items'], q):
                h = int(it[2]); w.write(f'{ccn[int(it[0])]},{tn},{QUARTER[h]},{h},{mn},' + ','.join(f'{v:.5g}' for v in row) + '\n')
print('written', os.path.join(OUT, 'forecasts.csv.gz'))
