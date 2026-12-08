"""Added analysis A (README, 8 Dec 2026; post hoc): early warning of a fall of more than 10%, from saved quarterly forecasts.
  python src/early_warning.py      -> results/early_warning.json and .md (test, every facility; validation sample as a check)"""
import json, os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C

W = C.wide(); QM, QL = C.quarterly(W); sel = json.load(open(os.path.join(C.ROOT, 'results/c3_by_horizon.json')))
keyf = lambda it: tuple(int(v) for v in it[:-1]); Qs = np.asarray(C.Q, float)
RUNS = {'test': dict(final='final-all', trees='trees-all', naive='naive-all', suf='-all'),
        'val': dict(final='gbm-stack-cal2', naive='naive', suf='')}


def prob_below(qf, thr):
    q = np.sort(qf, -1); p = np.empty(len(thr))
    for n in range(len(thr)):
        if thr[n] <= q[n, 0]: p[n] = 0.05
        elif thr[n] > q[n, -1]: p[n] = 0.95
        else: p[n] = np.interp(thr[n], q[n], Qs)
    return p


def auc(p, e):
    r = np.argsort(np.argsort(p)) + 1.0; npos = e.sum(); nneg = len(e) - npos
    if npos == 0 or nneg == 0: return float('nan')
    # average ranks for ties
    from scipy.stats import rankdata
    r = rankdata(p); return float((r[e].sum() - npos * (npos + 1) / 2) / (npos * nneg))


def watch(p, e, o):
    hit = [];
    for q in np.unique(o):
        m = o == q; k = max(1, int(round(0.1 * m.sum()))); top = np.argsort(-p[m])[:k]; hit.append(e[m][top])
    return float(np.concatenate(hit).mean())


out, lines = {}, []
for split, R in RUNS.items():
    D = os.path.join(C.ROOT, 'results/forecasts', split)
    for target, ev in (('census', 'E1 residents fall >10%'), ('hprd', 'E2 nurse hours per resident day fall >10%')):
        names = {k: v for k, v in R.items() if k != 'suf'}
        names.update({f'c3:{n}': n + R['suf'] for n in set(sel[target].values())})
        zs = {k: np.load(os.path.join(D, f'quarterly__{target}__{n}.npz')) for k, n in names.items()}
        common = set.intersection(*[set(map(keyf, z['items'])) for z in zs.values()]); F = {}
        for k, z in zs.items():
            items = z['items']; keep = np.array([keyf(it) in common for it in items]); o_ = np.lexsort(items[keep][:, :-1].T[::-1])
            it = items[keep][o_]; F[k] = z['qf'][keep][o_][:, 0, :]
        i, o, h = it[:, 0].astype(int), it[:, 1].astype(int), it[:, 2].astype(int); x = QM[target]
        base, y = x[i, o], x[i, o + h]; ok = np.isfinite(base) & np.isfinite(y) & (base > 0)
        ref = np.zeros_like(F['final']);
        for hh, n in sel[target].items(): ref[h == int(hh)] = F[f'c3:{n}'][h == int(hh)]
        M = {k: F[k] for k in ('final', 'trees', 'naive') if k in F}; M['chronos-3 reference'] = ref
        thr = 0.9 * base; e = y < thr
        P = {k: prob_below(v[ok], thr[ok]) for k, v in M.items()}; B = {k: (p - e[ok]) ** 2 for k, p in P.items()}
        for hh in (1, 2, 3, 4):
            m = h[ok] == hh; rows = []
            for k in M:
                r = C.ratio_ci(B[k][m], B['chronos-3 reference'][m], i[ok][m], n_boot=1000)
                res = dict(brier=float(B[k][m].mean()), brier_ratio=[float(v) for v in r], auc=auc(P[k][m], e[ok][m]),
                           watchlist_hit=watch(P[k][m], e[ok][m], o[ok][m]), base_rate=float(e[ok][m].mean()), n=int(m.sum()))
                out[f'{split}/{target}/h{hh}/{k}'] = res; rows.append((k, res))
            lines += [f'\n### {split}: {ev}, h={hh} ({rows[0][1]["n"]} forecasts; events {rows[0][1]["base_rate"] * 100:.1f}%)\n',
                      '| Model | Brier | vs Chronos-3 (95% interval) | AUC | Events in top-10% watch list |', '|---|---|---|---|---|']
            lines += [f'| {k} | {r["brier"]:.4f} | {r["brier_ratio"][0]:.3f} ({r["brier_ratio"][1]:.3f}, {r["brier_ratio"][2]:.3f}) | {r["auc"]:.3f} | {r["watchlist_hit"] * 100:.1f}% |'
                      for k, r in sorted(rows, key=lambda kr: kr[1]['brier'])]
json.dump(out, open(os.path.join(C.ROOT, 'results/early_warning.json'), 'w'), indent=1)
open(os.path.join(C.ROOT, 'results/early_warning.md'), 'w').write('\n'.join(lines) + '\n'); print('\n'.join(lines))
