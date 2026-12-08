"""Added analysis C (README, 8 Dec 2026; post hoc): where the gain over Chronos-3 comes from, test split, every facility.
  python src/gain_breakdown.py      -> results/gain_breakdown.json and .md"""
import json, os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C

W = C.wide(); QM, QL = C.quarterly(W); sel = json.load(open(os.path.join(C.ROOT, 'results/c3_by_horizon.json')))
A = np.load(os.path.join(C.ROOT, 'data/attrs.npz'), allow_pickle=True); years = A['years']
keyf = lambda it: tuple(int(v) for v in it[:-1]); D = os.path.join(C.ROOT, 'results/forecasts/test')


def ffill(a):           # latest finite value at or before each year
    a = a.copy()
    for j in range(1, a.shape[1]): a[:, j] = np.where(np.isfinite(a[:, j]), a[:, j], a[:, j - 1])
    return a


beds, ctrl, rural = ffill(A['beds']), ffill(A['control']), ffill(A['rural'])
qid = W['dates'].astype('datetime64[M]').astype(int) // 3; qid -= qid[0]
chow_q = {}
for f, d in zip(A['chow_fac'], A['chow_day']):
    if 0 <= int(d) < len(qid): chow_q.setdefault(int(f), []).append(int(qid[int(d)]))
out, lines = {}, []
for target in C.QUARTERLY_TARGETS:
    names = {'final': 'final-all', **{f'c3:{n}': n + '-all' for n in set(sel[target].values())}}
    zs = {k: np.load(os.path.join(D, f'quarterly__{target}__{n}.npz')) for k, n in names.items()}
    common = set.intersection(*[set(map(keyf, z['items'])) for z in zs.values()]); S = {}
    for k, z in zs.items():
        items = z['items']; keep = np.array([keyf(it) in common for it in items]); o_ = np.lexsort(items[keep][:, :-1].T[::-1])
        it = items[keep][o_]; i = it[:, 0].astype(int)
        y = np.array([QM[target][a, int(q) + int(h)] for a, q, h in zip(i, it[:, 1], it[:, 2])])[:, None]
        S[k] = C.score(z['qf'][keep][o_], y, it[:, -1])
    i, o, h = it[:, 0].astype(int), it[:, 1].astype(int), it[:, 2].astype(int)
    pk = 'pb_sum' if target == 'ctr_share' else 'sql'; ref = np.zeros(len(i))
    for hh, n in sel[target].items(): ref[h == int(hh)] = S[f'c3:{n}'][pk][h == int(hh)]
    fin = S['final'][pk]
    yi = np.clip(np.array([int(QL[q][:4]) for q in o]) - years[0], 0, len(years) - 1)
    b, c, r = beds[i, yi], ctrl[i, yi], rural[i, yi]
    G = {'Beds below 60': b < 60, 'Beds 60 to 119': (b >= 60) & (b < 120), 'Beds 120 and more': b >= 120,
         'For-profit': (c >= 3) & (c <= 6), 'Non-profit': (c >= 1) & (c <= 2), 'Government': (c >= 7) & (c <= 13),
         'Rural': r == 1, 'Urban': r == 0,
         'Owner changed in the 2 years before': np.array([any(oo - 7 <= q <= oo for q in chow_q.get(int(f), [])) for f, oo in zip(i, o)])}
    G['No owner change in the 2 years before'] = ~G['Owner changed in the 2 years before']
    st = W['state'][i]
    for s_ in sorted(set(st)):
        if len(set(i[st == s_])) >= 100: G[f'State {s_}'] = st == s_
    lines += [f'\n### {target} (primary {"WQL" if pk == "pb_sum" else "SQL"}; ratio final / Chronos-3 reference)\n',
              '| Group | Facilities | Forecasts | Ratio (95% interval) |', '|---|---|---|---|']
    for g, m in G.items():
        if m.sum() < 500: continue
        rr = C.ratio_ci(fin[m], ref[m], i[m], n_boot=1000)
        out[f'{target}/{g}'] = dict(ratio=[float(v) for v in rr], n=int(m.sum()), facilities=int(len(set(i[m]))))
        lines.append(f'| {g} | {len(set(i[m]))} | {int(m.sum())} | {rr[0]:.3f} ({rr[1]:.3f}, {rr[2]:.3f}) |')
json.dump(out, open(os.path.join(C.ROOT, 'results/gain_breakdown.json'), 'w'), indent=1)
open(os.path.join(C.ROOT, 'results/gain_breakdown.md'), 'w').write('\n'.join(lines) + '\n'); print('\n'.join(lines))
