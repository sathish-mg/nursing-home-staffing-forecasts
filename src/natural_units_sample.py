"""Post hoc, presentation only: sample (2,000 facilities) median-forecast error in natural units, every baseline."""
import glob, json, os, sys
import numpy as np
sys.path.insert(0, 'src'); import common as C
W = C.wide(); QM, QL = C.quarterly(W); D = 'results/forecasts/test/'; out = {}
sel = json.load(open('results/c3_by_horizon.json')); keyf = lambda it: tuple(int(v) for v in it[:-1])
for target in C.QUARTERLY_TARGETS:
    fs = sorted(glob.glob(f'{D}quarterly__{target}__*.npz'))
    names = [os.path.basename(f)[:-4].split('__')[2] for f in fs]
    names = [n for n in names if not n.endswith('-all') or n in ('final-all', 'trees-all')]
    zs = {n: np.load(f'{D}quarterly__{target}__{n}.npz') for n in names}
    common = set.intersection(*[set(map(keyf, z['items'])) for z in zs.values()]); med = {}
    for n, z in zs.items():
        items = z['items']; keep = np.array([keyf(it) in common for it in items]); o = np.lexsort(items[keep][:, :-1].T[::-1])
        it = items[keep][o]; med[n] = np.sort(z['qf'][keep][o], -1)[:, 0, 4]
    i = it[:, 0].astype(int); h = it[:, 2].astype(int)
    y = np.array([QM[target][a, int(o) + int(k)] for a, o, k in zip(i, it[:, 1], it[:, 2])])
    ref = np.zeros(len(y))
    for k, n in sel[target].items(): ref[h == int(k)] = med[n][h == int(k)]
    med['chronos-3-best-by-horizon'] = ref
    out[target] = {'n': int(len(y)), 'facilities': int(len(set(i))), 'mae': {n: float(np.abs(m - y).mean()) for n, m in med.items()}}
json.dump(out, open('results/natural_units_test_sample.json', 'w'), indent=1)
for t, d in out.items(): print(t, d['n'], d['facilities'], sorted(((round(v, 4), n) for n, v in d['mae'].items())))
