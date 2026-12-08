"""Score the prospective round (forecasts frozen 8 Dec 2026, origin 2026Q2) once CMS has published a target quarter.
Written 8 Dec 2026, before any 2026Q3 data existed; see PREDICTION.md. Do not change it after the data is seen.

  1. Download the new PBJ quarter(s) and rebuild the panel with the unchanged build script (src/build_panel.py).
  2. python src/score_prospective.py            (scores every target quarter that is now observed)
     python src/score_prospective.py --selftest (exercises the code with a fake target; prints nothing meaningful)

Rules, fixed in advance: every frozen item whose target quarter has 60+ observed days (common.quarterly); the items that
all compared models share; metric SQL for census and hprd, WQL (summed pinball) for contract share; reference = the
Chronos-3 variant chosen per horizon on validation (results/c3_by_horizon.json, the -all runs); 95% bootstrap interval
over facilities, 1000 resamples, seed 0 (common.ratio_ci). Output: results/scores_prospective.md and .json."""
import hashlib, json, os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C

P = os.path.join(C.ROOT, 'results/forecasts/prospective'); ORIGIN = '2026Q2'; SELFTEST = '--selftest' in sys.argv
MODELS = ['final-all', 'trees-all', 'chronos-3-tiny-all', 'chronos-3-mini-all', 'chronos-3-mini-qdaily-all']

# 1. the files must be the ones frozen on 8 Dec 2026
for line in open(os.path.join(P, 'SHA256SUMS')):
    h, f = line.split(); f = f.lstrip('*')
    assert hashlib.sha256(open(os.path.join(P, os.path.basename(f)), 'rb').read()).hexdigest() == h, f'checksum mismatch: {f}'

W = C.wide(); QM, QL = C.quarterly(W); o = int(np.flatnonzero(QL == ORIGIN)[0])
sel = json.load(open(os.path.join(C.ROOT, 'results/c3_by_horizon.json'))); keyf = lambda it: tuple(int(v) for v in it[:-1])
lines, out = [], {}
for target in C.QUARTERLY_TARGETS:
    zs = {n: np.load(os.path.join(P, f'quarterly__{target}__{n}.npz')) for n in MODELS}
    assert all(int(z['items'][0, 1]) == o for z in zs.values()), 'origin index differs from the frozen files'
    common = set.intersection(*[set(map(keyf, z['items'])) for z in zs.values()])
    for h in (1, 2, 3, 4):
        if o + h >= len(QL) and not SELFTEST: continue
        S = {}
        for n, z in zs.items():
            items = z['items']; keep = np.array([keyf(it) in common and int(it[2]) == h for it in items])
            order = np.lexsort(items[keep][:, :-1].T[::-1]); it = items[keep][order]; qf = z['qf'][keep][order]; i = it[:, 0].astype(int)
            if SELFTEST: y = np.sort(zs['chronos-3-tiny-all']['qf'][keep][order], -1)[:, 0, 4] * 1.01
            else: y = QM[target][i, o + h]
            ok = np.isfinite(y); S[n] = (C.score(qf[ok], y[ok][:, None], it[ok, -1]), i[ok])
        if not len(S['final-all'][1]): continue
        quarter = QL[o + h] if o + h < len(QL) else f'h={h} (selftest)'
        S['chronos-3-reference'] = S[sel[target][str(h)] + '-all']
        pk = 'pb_sum' if target == 'ctr_share' else 'sql'; ref = S['chronos-3-reference']
        lines += [f'\n### {target}, {quarter} (h={h}; {len(ref[1])} facilities; reference {sel[target][str(h)]}; primary {"WQL" if pk == "pb_sum" else "SQL"})\n',
                  '| Model | vs reference (95% interval) | SQL | WQL | 80% coverage |', '|---|---|---|---|---|']
        for n in sorted(S, key=lambda n: S[n][0][pk].mean()):
            s, i = S[n]; r = C.ratio_ci(s[pk], ref[0][pk], i); m = C.summarize(s)
            out[f'{target}/{quarter}/{n}'] = dict(m, ratio=[float(x) for x in r], h=h)
            lines.append(f"| {n} | {r[0]:.3f} ({r[1]:.3f}, {r[2]:.3f}) | {m['sql']:.4f} | {m['wql']:.4f} | {m['cov80']:.3f} |")
if not lines: print('No target quarter after 2026Q2 is in the panel yet: nothing to score.'); sys.exit(0)
print('\n'.join(lines))
if not SELFTEST:
    open(os.path.join(C.ROOT, 'results/scores_prospective.md'), 'w').write('\n'.join(lines) + '\n')
    json.dump(out, open(os.path.join(C.ROOT, 'results/scores_prospective.json'), 'w'), indent=1)
