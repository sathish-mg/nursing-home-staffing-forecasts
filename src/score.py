"""Score every saved forecast on the items all models share, and compare each with a reference model.
  python src/score.py val [reference-prefix, default chronos-3]
Writes results/scores_<split>.md and .json. The reference per task-target is the best model whose name starts with the prefix."""
import glob, json, os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C

split = sys.argv[1]; refp = sys.argv[2] if len(sys.argv) > 2 else 'chronos-3'
W = C.wide(); QM, QL = C.quarterly(W); out = {}; lines = []
files = sorted(glob.glob(os.path.join(C.ROOT, 'results/forecasts', split, '*.npz')))
ALL = bool(os.environ.get('ALL'))        # ALL=1: score the every-facility files (-all); default: the 2,000-facility gate sample only
own = lambda f: os.path.basename(f)[:-4].split('__')[2].startswith(('final', 'trees'))     # this project's locked models exist only as every-facility runs
files = [f for f in files if f.endswith('-all.npz') == ALL or (not ALL and split == 'test' and own(f))]
for task, targets in (('daily', C.DAILY_TARGETS), ('quarterly', C.QUARTERLY_TARGETS)):
    for target in targets:
        fs = {os.path.basename(f)[:-4].split('__')[2]: np.load(f) for f in files if os.path.basename(f).startswith(f'{task}__{target}__')}
        if not fs: continue
        keyf = lambda it: tuple(int(v) for v in it[:-1])
        common = set.intersection(*[set(map(keyf, z['items'])) for z in fs.values()]); S = {}
        for name, z in fs.items():
            items = z['items']; keep = np.array([keyf(it) in common for it in items]); order = np.lexsort(items[keep][:, :-1].T[::-1])
            it = items[keep][order]; qf = z['qf'][keep][order]; i = it[:, 0].astype(int)
            if task == 'daily': y = np.stack([W[target][a, int(t):int(t) + C.H_DAILY] for a, t in zip(i, it[:, 1])])
            else: y = np.array([QM[target][a, int(o) + int(h)] for a, o, h in zip(i, it[:, 1], it[:, 2])])[:, None]
            S[name] = (C.score(qf, y, it[:, -1]), i, it)
        if task == 'quarterly':       # strictest reference: the best Chronos-3 variant at each horizon, chosen on validation data
            mp = os.path.join(C.ROOT, 'results/c3_by_horizon.json'); sel = json.load(open(mp)) if os.path.exists(mp) else {}
            if ALL: sel = {t: {h: n + '-all' for h, n in d.items()} for t, d in sel.items()}     # same selection, every-facility runs
            k0 = 'pb_sum' if target == 'ctr_share' else 'sql'; c3 = [n for n in S if n.startswith(refp)]
            if split == 'val' and c3 and not ALL:
                sel[target] = {str(h): min(c3, key=lambda n: S[n][0][k0][S[n][2][:, 2] == h].mean()) for h in (1, 2, 3, 4)}; json.dump(sel, open(mp, 'w'), indent=1)
            if target in sel and all(n in S for n in sel[target].values()):
                it0 = S[c3[0]][2]; parts = {k: np.zeros(len(it0)) for k in S[c3[0]][0]}
                for h, n in sel[target].items():
                    m = it0[:, 2] == int(h)
                    for k in parts: parts[k][m] = S[n][0][k][m]
                S[refp + '-best-by-horizon'] = (parts, S[c3[0]][1], it0)
        pk = 'pb_sum' if target == 'ctr_share' else 'sql'      # contract share: weighted quantile loss is primary (README amendment)
        ref = min((n for n in S if n.startswith(refp)), key=lambda n: S[n][0][pk].mean(), default=None)
        rp = os.path.join(C.ROOT, 'results/reference_val.json'); saved = json.load(open(rp)) if os.path.exists(rp) else {}
        if split == 'val' and not ALL: saved[f'{task}/{target}'] = ref; json.dump(saved, open(rp, 'w'), indent=1)
        elif split != 'val':        # the reference is the configuration chosen on validation data, never re-chosen on the test split
            want = saved.get(f'{task}/{target}', '') + ('-all' if ALL and not saved.get(f'{task}/{target}', '').endswith('by-horizon') else '')
            if want not in S: lines.append(f'\n### {task} / {target}: reference {want} has no forecasts yet; not scored\n'); continue
            ref = want
        lines += [f'\n### {task} / {target}  (items {len(common)}, facilities {len(set(k[0] for k in common))}; reference {ref}; primary {"WQL" if pk == "pb_sum" else "SQL"})\n',
                  '| Model | SQL | vs reference (95% interval) | MASE | WQL | 80% coverage |' + (' SQL h=1 | h=2 | h=3 | h=4 |' if task == 'quarterly' else ''), '|---|---|---|---|---|---|' + ('---|---|---|---|' if task == 'quarterly' else '')]
        for name in sorted(S, key=lambda n: S[n][0][pk].mean()):
            s, i, it = S[name]; m = C.summarize(s); r = C.ratio_ci(s[pk], S[ref][0][pk], i) if ref else (float('nan'),) * 3
            if task == 'quarterly': extra = [float(s['sql'][it[:, 2] == h].mean()) for h in (1, 2, 3, 4)]
            else: extra = []
            out[f'{task}/{target}/{name}'] = dict(m, ratio=r, ref=ref)
            row = f"| {name} | {m['sql']:.4f} | {r[0]:.3f} ({r[1]:.3f}, {r[2]:.3f}) | {m['mase']:.4f} | {m['wql']:.4f} | {m['cov80']:.3f} |"
            lines.append(row + ''.join(f' {e:.4f} |' for e in extra))
open(os.path.join(C.ROOT, f'results/scores_{split}{"_all" if ALL else ""}.md'), 'w').write('\n'.join(lines) + '\n'); json.dump(out, open(os.path.join(C.ROOT, f'results/scores_{split}{"_all" if ALL else ""}.json'), 'w'), indent=1)
print('\n'.join(lines))
