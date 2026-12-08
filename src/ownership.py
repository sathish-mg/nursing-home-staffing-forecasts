"""Ownership-change analysis (specification in README.md, 8 Dec 2026).
  python src/ownership.py chronos-3-tiny train,val
Prints, per target and event time, the effect (event error - comparison error) with a 95% interval; writes results/ownership_<model>_<splits>.json."""
import json, os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C

model, splits = sys.argv[1], sys.argv[2].split(',')
assert 'test' not in splits or os.path.exists(os.path.join(C.ROOT, 'LOCK.md')), 'test split is read only after the lock'
W = C.wide(); QM, QL = C.quarterly(W); A = np.load(os.path.join(C.ROOT, 'data/attrs.npz')); nq = len(QL); n = len(W['ccn'])
dates = W['dates']; qid = dates.astype('datetime64[M]').astype(int) // 3; qid = qid - qid[0]
state = np.unique(W['state'], return_inverse=True)[1]
ok = (A['chow_day'] >= 0) & (A['chow_day'] < len(dates)); ef, eq = A['chow_fac'][ok], qid[A['chow_day'][ok]]
chg = np.zeros((n, nq), bool); chg[ef, eq] = True
events = sorted({(int(i), int(e)) for i, e in zip(ef, eq) if not chg[i, max(0, e - 8):e].any()})
GROUP = os.environ.get('GROUP')      # buyer type (README, 'buyer types'): keep only events whose buyer is in the group
if GROUP:
    B = np.load(os.path.join(C.ROOT, 'data/buyer_types.npz')); okb = (B['day'] >= 0) & (B['day'] < len(dates))
    keep = {(int(i), int(qid[t])) for i, t, g in zip(B['fac'][okb], B['day'][okb], B[GROUP][okb]) if g}
    events = [ev for ev in events if ev in keep]; print('group', GROUP, 'events', len(events))
print('facilities with 2+ changes', int((chg.sum(1) > 1).sum()), 'with any', int(chg.any(1).sum()))
print('events in panel', int(ok.sum()), 'distinct facility-quarters', int(chg.sum()), 'kept', len(events), flush=True)
rng = np.random.default_rng(0); out = {}
def load(target):
    look = {}
    for sp in splits:
        for sfx in ('-all', ''):
            f = os.path.join(C.ROOT, 'results/forecasts', sp, f'quarterly__{target}__{model}{sfx}.npz')
            if os.path.exists(f):
                z = np.load(f); look.update({(int(i), int(o), int(h)): q for (i, o, h, _), q in zip(z['items'], z['qf'][:, 0, :])})
    return look


for target in C.QUARTERLY_TARGETS + ['hours']:
    if target == 'hours':     # mean daily nurse hours = census x hours per resident day; counterfactual = product of the two median forecasts (an approximation)
        lc, lh = load('census'), load('hprd'); keys = [k for k in lc if k in lh]; I, O, H = (np.array(v) for v in zip(*keys))
        y = QM['census'][I, O + H] * QM['hprd'][I, O + H]; err = y - np.array([lc[k][4] * lh[k][4] for k in keys]); outside = np.full(len(keys), np.nan); level = QM['census'][I, O] * QM['hprd'][I, O]
    else:
        look = load(target); I, O, H = (np.array(v) for v in zip(*look)); qf = np.stack(list(look.values())); y = QM[target][I, O + H]
        err = y - qf[:, 4]; outside = ((y < qf[:, 0]) | (y > qf[:, 8])).astype(float); level = QM[target][I, O]
    clean = np.array([not chg[i, max(0, o - 8):o + 5].any() for i, o in zip(I, O)])
    cell = {}; nat = {}
    for k in np.flatnonzero(clean):
        cell.setdefault((int(O[k]), int(H[k]), int(state[I[k]])), []).append(k); nat.setdefault((int(O[k]), int(H[k])), []).append(k)
    cmean = lambda v, o, h, s: v[cell[(o, h, s)]].mean() if len(cell.get((o, h, s), ())) >= 5 else v[nat[(o, h)]].mean()
    row = {(int(i), int(o), int(h)): k for k, (i, o, h) in enumerate(zip(I, O, H))}
    unit = {'census': 'residents', 'hprd': 'hours per resident day', 'ctr_share': 'share of hours', 'hours': 'nurse hours per day'}[target]; out[target] = {}
    def est(evs, shift, h):
        fac, d, dp, oe, oc = [], [], [], [], []
        for i, e in evs:
            k = row.get((i, e - shift, h))
            if k is None or (e - shift, h) not in nat: continue
            c = cmean(err, e - shift, h, int(state[i])); fac.append(i); d.append(err[k] - c); dp.append((err[k] - c) / level[k] if target != 'ctr_share' else 0.0)
            oe.append(outside[k]); oc.append(cmean(outside, e - shift, h, int(state[i])))
        if len(d) < 30: return None
        fac, d, dp = np.array(fac), np.array(d), np.array(dp); u, inv = np.unique(fac, return_inverse=True); bs = []
        for _ in range(1000):
            w = np.bincount(rng.integers(0, len(u), len(u)), minlength=len(u))[inv]; bs.append(((d * w).sum() / w.sum(), (dp * w).sum() / w.sum()))
        lo, hi = np.percentile(np.array(bs), [2.5, 97.5], axis=0)
        return dict(event_time=(h - 5) if shift == 5 else (h - 1), n=len(d), effect=float(d.mean()), lo=float(lo[0]), hi=float(hi[0]), pct=float(dp.mean()), pct_lo=float(lo[1]), pct_hi=float(hi[1]),
                    median=float(np.median(d)), outside80_events=float(np.mean(oe)), outside80_comparison=float(np.mean(oc)))

    def show(label, r):
        pct = '' if target == 'ctr_share' else f"  = {100 * r['pct']:+.2f}% ({100 * r['pct_lo']:+.2f}, {100 * r['pct_hi']:+.2f}) of pre-change level"
        print(f"{target:9s} {label:9s} quarter {r['event_time']:+d}  n {r['n']:5d}  effect {r['effect']:+.4f} ({r['lo']:+.4f}, {r['hi']:+.4f}) {unit}{pct}  median {r['median']:+.4f}  outside 80%: {r['outside80_events']:.3f} vs {r['outside80_comparison']:.3f}", flush=True)

    yr = lambda e: int(QL[e][:4])
    for label, lo_y, hi_y in (('all', 0, 9999), ('2019', 2019, 2019), ('2020-21', 2020, 2021), ('2022-23', 2022, 2023), ('2024', 2024, 2024), ('2025-26', 2025, 2026)):
        evs = [(i, e) for i, e in events if lo_y <= yr(e) <= hi_y]
        for name, shift in (('placebo', 5), ('post', 1)):
            for h in ((1, 2, 3, 4) if label == 'all' else (4,)):
                r = est(evs, shift, h)
                if r: out[target][f'{label}_{name}_h{h}'] = r; show(label, r)
json.dump(dict(model=model, splits=splits, events=len(events), results=out), open(os.path.join(C.ROOT, f'results/ownership_{model}_{"+".join(splits)}' + (f'_{GROUP}' if GROUP else '') + '.json'), 'w'), indent=1)
