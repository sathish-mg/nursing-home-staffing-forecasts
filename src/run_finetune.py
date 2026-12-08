"""Added analysis B (README, 8 Dec 2026; post hoc): Chronos-2 fully fine-tuned on quarterly series, one model per target.
  python src/run_finetune.py val                 learning rates 1e-6 and 1e-5 on validation (2,000-facility sample); prints the choice
  python src/run_finetune.py test --lr 1e-5      refit on series to 2024Q4; forecasts for the test items (sample and every facility)
Selection is computed here from common.score, so results/reference_val.json and results/c3_by_horizon.json are never rewritten."""
import argparse, json, os, sys, time
import numpy as np, torch
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C
from chronos import BaseChronosPipeline

ap = argparse.ArgumentParser(); ap.add_argument('split', choices=['val', 'test']); ap.add_argument('--lr', type=float)
ap.add_argument('--steps', type=int, default=1000); ap.add_argument('--targets', default=','.join(C.QUARTERLY_TARGETS))
ap.add_argument('--smoke', action='store_true', help='a few steps on one target, nothing saved'); a = ap.parse_args()
W = C.wide(); QM, QL = C.quarterly(W); cut = int(np.flatnonzero(QL == {'val': '2023Q4', 'test': '2024Q4'}[a.split])[0])
sample = C.sample_facilities(len(W['ccn'])); CK = os.path.expanduser('~/ftckpt'); t0 = time.time(); out = {}


def train_series(x):
    s = []
    for i in range(x.shape[0]):
        v = x[i, :cut + 1]; f = np.flatnonzero(np.isfinite(v))
        if len(f) >= 8: s.append(v[f[0]:].astype(np.float32))
    return s


def forecast(pipe, x, items):
    pairs = sorted({(i, o) for i, o, _, _ in items}); pos = {p: n for n, p in enumerate(pairs)}; f = []
    for s in range(0, len(pairs), 2048):
        q, _ = pipe.predict_quantiles([x[i, :o + 1].astype(np.float32) for i, o in pairs[s:s + 2048]], prediction_length=4,
                                      quantile_levels=[float(v) for v in C.Q], batch_size=256)
        f += [np.asarray(t.float().cpu()) for t in q]
    f = np.stack(f).reshape(len(pairs), 4, 9)
    return np.stack([f[pos[(i, o)], h - 1] for i, o, h, _ in items])[:, None, :]


for target in a.targets.split(','):
    x = QM[target]; series = train_series(x); lrs = [a.lr] if a.split == 'test' else [1e-6, 1e-5]
    for lr in lrs:
        base = BaseChronosPipeline.from_pretrained('amazon/chronos-2', device_map='cuda', dtype=torch.float32)
        ft = base.fit(series, prediction_length=4, learning_rate=lr, num_steps=20 if a.smoke else a.steps, batch_size=64, min_past=8,
                      output_dir=os.path.join(CK, f'{a.split}-{target}-{lr:g}'))
        runs = [(sample, '')] + ([(None, '-all')] if a.split == 'test' else [])
        for fac, suf in runs:
            items = C.quarterly_items(QM, QL, target, a.split, fac); qf = forecast(ft, x, items)
            y = np.array([x[i, o + h] for i, o, h, _ in items])[:, None]; s = C.score(qf, y, np.array([it[3] for it in items]))
            m = C.summarize(s); key = 'wql' if target == 'ctr_share' else 'sql'
            print(a.split, target, f'lr={lr:g}', suf or 'sample', {k: round(v, 4) for k, v in m.items() if k != 'n'}, f'{time.time() - t0:.0f}s', flush=True)
            if a.smoke: continue
            name = 'chronos-2-ft' + (f'-lr{lr:g}' if a.split == 'val' else '') + suf
            C.save_forecast(name, 'quarterly', target, a.split, qf, items); out[f'{target}/{lr:g}{suf}'] = m[key]
        del base, ft; torch.cuda.empty_cache()
    if a.smoke: break
if a.split == 'val' and not a.smoke:
    choice = {t: min((1e-6, 1e-5), key=lambda lr: out[f'{t}/{lr:g}']) for t in a.targets.split(',')}
    print('chosen learning rate by target:', choice); json.dump({'val_loss': out, 'chosen': choice}, open(os.path.join(C.ROOT, 'results/finetune_val.json'), 'w'), indent=1)
