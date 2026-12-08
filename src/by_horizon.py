"""Post hoc, from saved test forecasts: loss ratio to the Chronos-3 reference by horizon, primary metric, every facility."""
import json, os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import common as C
W = C.wide(); QM, QL = C.quarterly(W); sel = json.load(open(os.path.join(C.ROOT, 'results/c3_by_horizon.json')))
keyf = lambda it: tuple(int(v) for v in it[:-1]); D = os.path.join(C.ROOT, 'results/forecasts/test'); out = {}
for target in C.QUARTERLY_TARGETS:
    names = ['final-all', 'trees-all', 'naive-all'] + sorted(set(v + '-all' for v in sel[target].values()))
    zs = {n: np.load(os.path.join(D, f'quarterly__{target}__{n}.npz')) for n in names}
    common = set.intersection(*[set(map(keyf, z['items'])) for z in zs.values()]); S = {}
    for n, z in zs.items():
        items = z['items']; keep = np.array([keyf(it) in common for it in items]); o = np.lexsort(items[keep][:, :-1].T[::-1])
        it = items[keep][o]; i = it[:, 0].astype(int)
        y = np.array([QM[target][a, int(q) + int(h)] for a, q, h in zip(i, it[:, 1], it[:, 2])])[:, None]
        S[n] = C.score(z['qf'][keep][o], y, it[:, -1])
    h = it[:, 2].astype(int); i = it[:, 0].astype(int); pk = 'pb_sum' if target == 'ctr_share' else 'sql'
    ref = np.zeros(len(h))
    for hh, n in sel[target].items(): ref[h == int(hh)] = S[n + '-all'][pk][h == int(hh)]
    for n in ('final-all', 'trees-all', 'naive-all'):
        out[f'{target}/{n}'] = [[float(v) for v in C.ratio_ci(S[n][pk][h == hh], ref[h == hh], i[h == hh])] for hh in (1, 2, 3, 4)]
    print(target, {n: [round(r[0], 3) for r in out[f'{target}/{n}']] for n in ('final-all', 'trees-all')})
json.dump(out, open(os.path.join(C.ROOT, 'results/test_by_horizon.json'), 'w'), indent=1)
