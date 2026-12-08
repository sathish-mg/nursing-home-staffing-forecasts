"""Post hoc, from saved test forecasts: loss ratio final / Chronos-3 reference for each target quarter and horizon, every facility."""
import json, sys
import numpy as np
sys.path.insert(0, 'src'); import common as C
W = C.wide(); QM, QL = C.quarterly(W); SPL = sys.argv[1] if len(sys.argv) > 1 else 'test'; D = f'results/forecasts/{SPL}/'; FIN = {}; SUF = '-all'; sel = json.load(open('results/c3_by_horizon.json'))
keyf = lambda it: tuple(int(v) for v in it[:-1]); out = {}
for target in C.QUARTERLY_TARGETS:
    fin = FIN.get(target, 'final-all'); names = [fin] + sorted(set(v + SUF for v in sel[target].values()))
    zs = {n: np.load(f'{D}quarterly__{target}__{n}.npz') for n in names}
    common = set.intersection(*[set(map(keyf, z['items'])) for z in zs.values()]); S = {}
    for n, z in zs.items():
        items = z['items']; keep = np.array([keyf(it) in common for it in items]); o = np.lexsort(items[keep][:, :-1].T[::-1])
        it = items[keep][o]; i = it[:, 0].astype(int)
        y = np.array([QM[target][a, int(q) + int(h)] for a, q, h in zip(i, it[:, 1], it[:, 2])])[:, None]
        S[n] = C.score(z['qf'][keep][o], y, it[:, -1])
    h = it[:, 2].astype(int); tq = (it[:, 1] + it[:, 2]).astype(int); i = it[:, 0].astype(int)
    k = 'pb_sum' if target == 'ctr_share' else 'sql'
    ref = {kk: np.zeros(len(h)) for kk in (k, 'cov80')}
    for hh, n in sel[target].items():
        m = h == int(hh)
        for kk in ref: ref[kk][m] = S[n + SUF][kk][m]
    rows = []
    for q in sorted(set(tq)):
        for hh in (1, 2, 3, 4):
            m = (tq == q) & (h == hh)
            if m.sum() < 1000: continue
            r = C.ratio_ci(S[fin][k][m], ref[k][m], i[m], n_boot=300)
            rows.append(dict(quarter=str(QL[q]), h=hh, n=int(m.sum()), ratio=[float(x) for x in r],
                             cov_ours=float(S[fin]['cov80'][m].mean()), cov_c3=float(ref['cov80'][m].mean())))
            if hh == 1: print(target, QL[q], hh, m.sum(), np.round(r, 3), round(rows[-1]['cov_ours'], 3), round(rows[-1]['cov_c3'], 3))
    out[target] = rows
json.dump(out, open(f'results/{SPL}_by_quarter.json', 'w'), indent=1)
