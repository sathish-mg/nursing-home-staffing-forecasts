"""Post hoc, presentation only: test errors of the median forecast in natural units (every facility). No model is run."""
import json, os, sys
import numpy as np
sys.path.insert(0, 'src'); import common as C
W = C.wide(); QM, QL = C.quarterly(W); D = 'results/forecasts/test/'; out = {}
sel = json.load(open('results/c3_by_horizon.json'))
keyf = lambda it: tuple(int(v) for v in it[:-1])
def load(task, target, names):
    zs = {n: np.load(f'{D}{task}__{target}__{n}.npz') for n in names}
    common = set.intersection(*[set(map(keyf, z['items'])) for z in zs.values()]); R = {}
    for n, z in zs.items():
        items = z['items']; keep = np.array([keyf(it) in common for it in items]); o = np.lexsort(items[keep][:, :-1].T[::-1])
        R[n] = (items[keep][o], np.sort(z['qf'][keep][o], -1))
    return R
for target in C.QUARTERLY_TARGETS:
    c3 = sorted(set(v + '-all' for v in sel[target].values()))
    R = load('quarterly', target, ['final-all', 'trees-all', 'naive-all'] + c3)
    it = R['final-all'][0]; i = it[:, 0].astype(int); h = it[:, 2].astype(int)
    y = np.array([QM[target][a, int(o) + int(k)] for a, o, k in zip(i, it[:, 1], it[:, 2])])
    med = {n: R[n][1][:, 0, 4] for n in R}; lo = {n: R[n][1][:, 0, 0] for n in R}; hi = {n: R[n][1][:, 0, 8] for n in R}
    ref = np.zeros(len(y)); rlo = np.zeros(len(y)); rhi = np.zeros(len(y))
    for k, n in sel[target].items():
        m = h == int(k); ref[m] = med[n + '-all'][m]; rlo[m] = lo[n + '-all'][m]; rhi[m] = hi[n + '-all'][m]
    M = {'Our model': med['final-all'], 'Our model, no Chronos-3': med['trees-all'], 'Chronos-3': ref, 'Repeat last quarter': med['naive-all']}
    res = {'n': int(len(y)), 'facilities': int(len(set(i))), 'mean_actual': float(np.mean(y))}
    for n, f in M.items():
        e = np.abs(f - y); res[n] = {'mae': float(e.mean()), 'by_h': [float(e[h == k].mean()) for k in (1, 2, 3, 4)]}
    # share of facilities where our median is closer on average (ties dropped)
    ef = np.bincount(i, np.abs(M['Our model'] - y)); er = np.bincount(i, np.abs(ref - y)); cnt = np.bincount(i) > 0
    res['fac_closer_ours'] = float((ef[cnt] < er[cnt]).mean()); res['fac_closer_c3'] = float((ef[cnt] > er[cnt]).mean())
    a, b = np.abs(M['Our model'] - y), np.abs(ref - y); res['item_closer_ours'] = float((a < b).mean()); res['item_closer_c3'] = float((a > b).mean())
    res['cover80_ours'] = float(((y >= lo['final-all']) & (y <= hi['final-all'])).mean()); res['cover80_c3'] = float(((y >= rlo) & (y <= rhi)).mean())
    res['width80_ours'] = float((hi['final-all'] - lo['final-all']).mean()); res['width80_c3'] = float((rhi - rlo).mean())
    out['quarterly/' + target] = res
for target, refn in (('census', 'chronos-3-base-all'), ('total_hrs', 'chronos-3-large-all')):
    R = load('daily', target, ['final-all', 'trees-all', 'naive-all', refn])
    it = R['final-all'][0]; i = it[:, 0].astype(int)
    y = np.stack([W[target][a, int(t):int(t) + C.H_DAILY] for a, t in zip(i, it[:, 1])])
    res = {'n': int(len(y)), 'mean_actual': float(np.nanmean(y))}
    for n, lab in (('final-all', 'Our model'), ('trees-all', 'Our model, no Chronos-3'), (refn, 'Chronos-3'), ('naive-all', 'Repeat last quarter')):
        e = np.abs(R[n][1][:, :, 4] - y); res[lab] = {'mae': float(np.nanmean(e))}
    out['daily/' + target] = res
json.dump(out, open('results/natural_units_test_all.json', 'w'), indent=1); print(json.dumps(out, indent=1))
