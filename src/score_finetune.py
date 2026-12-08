"""Added analysis B (post hoc): score chronos-2-ft against the Chronos-3 reference on the test split, the same way as
src/score.py, but writing results/finetune_test.json/.md so the locked score files are not rewritten."""
import json, os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C
W = C.wide(); QM, QL = C.quarterly(W); sel = json.load(open(os.path.join(C.ROOT, 'results/c3_by_horizon.json')))
keyf = lambda it: tuple(int(v) for v in it[:-1]); D = os.path.join(C.ROOT, 'results/forecasts/test'); out, lines = {}, []
SETS = {'every facility': (['final-all', 'trees-all', 'chronos-2-ft-all', 'naive-all'], '-all'),
        '2,000-facility sample': (['final-all', 'chronos-2-ft', 'chronos-2', 'timesfm-3', 'naive'], '')}
for label, (models, suf) in SETS.items():
    for target in C.QUARTERLY_TARGETS:
        names = models + sorted(set(v + suf for v in sel[target].values()))
        zs = {n: np.load(os.path.join(D, f'quarterly__{target}__{n}.npz')) for n in names}
        common = set.intersection(*[set(map(keyf, z['items'])) for z in zs.values()]); S = {}
        for n, z in zs.items():
            items = z['items']; keep = np.array([keyf(it) in common for it in items]); o = np.lexsort(items[keep][:, :-1].T[::-1])
            it = items[keep][o]; i = it[:, 0].astype(int)
            y = np.array([QM[target][a, int(q) + int(h)] for a, q, h in zip(i, it[:, 1], it[:, 2])])[:, None]
            S[n] = C.score(z['qf'][keep][o], y, it[:, -1])
        h = it[:, 2].astype(int); i = it[:, 0].astype(int); pk = 'pb_sum' if target == 'ctr_share' else 'sql'
        ref = np.zeros(len(h))
        for hh, n in sel[target].items(): ref[h == int(hh)] = S[n + suf][pk][h == int(hh)]
        lines += [f'\n### {label}: {target} ({len(h)} forecasts, {len(set(i))} facilities)\n', '| Model | vs Chronos-3 reference (95% interval) | 80% coverage |', '|---|---|---|']
        for n in sorted(models, key=lambda n: S[n][pk].mean()):
            r = C.ratio_ci(S[n][pk], ref, i); out[f'{label}/{target}/{n}'] = dict(ratio=[float(v) for v in r], cov80=float(S[n]['cov80'].mean()))
            lines.append(f"| {n} | {r[0]:.3f} ({r[1]:.3f}, {r[2]:.3f}) | {S[n]['cov80'].mean():.3f} |")
json.dump(out, open(os.path.join(C.ROOT, 'results/finetune_test.json'), 'w'), indent=1)
open(os.path.join(C.ROOT, 'results/finetune_test.md'), 'w').write('\n'.join(lines) + '\n'); print('\n'.join(lines))
