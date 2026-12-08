"""Fine-tune Chronos-2 on the training period and forecast the gate sample.
  python src/finetune_c2.py autogluon/chronos-2-small daily val --steps 3000 --lr 1e-5 [--cov] [--tag name]
Training series end at the last training day (2023-12-31 for val; 2024-12-31 for test), all facilities, both targets in
one model. --cov adds calendar covariates known in advance (weekday, days to the nearest holiday) and, for nurse hours,
the census as a past-only covariate."""
import argparse, os, sys, time
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C

ap = argparse.ArgumentParser(); ap.add_argument('model'); ap.add_argument('task'); ap.add_argument('split')
ap.add_argument('--steps', type=int, default=3000); ap.add_argument('--lr', type=float, default=1e-5); ap.add_argument('--mode', default='full')
ap.add_argument('--batch', type=int, default=64); ap.add_argument('--ctx', type=int, default=1024); ap.add_argument('--cov', action='store_true'); ap.add_argument('--tag')
ap.add_argument('--zero', action='store_true', help='skip fine-tuning: zero-shot with the same inputs')
a = ap.parse_args()
import torch
from chronos import BaseChronosPipeline
W = C.wide(); QM, QL = C.quarterly(W); fac = C.sample_facilities(len(W['ccn'])); dates = W['dates']
end_day = int(np.flatnonzero(dates == np.datetime64('2023-12-31' if a.split == 'val' else '2024-12-31'))[0]) + 1
name = a.tag or (a.model.split('/')[-1] + ('-zs' if a.zero else '-ft') + ('-cov' if a.cov else '')); t0 = time.time()
if a.cov:   # calendar for every day plus one horizon beyond the last
    ext = np.arange(dates[0], dates[-1] + C.H_DAILY + 1); hdist, _ = C.holidays(ext); dow = ((ext.astype(int) + 3) % 7).astype(np.float32)


def daily_input(target, i, lo, hi, future):
    """Series i over days [lo, hi). With --cov: weekday and holiday distance (known ahead) and, for hours, census (past only)."""
    y = W[target][i, lo:hi]
    if not a.cov: return y
    past = {'dow': dow[lo:hi], 'hol': hdist[lo:hi]}
    d = {'target': y, 'past_covariates': past}
    if target == 'total_hrs': past['census'] = W['census'][i, lo:hi]
    if future: d['future_covariates'] = {'dow': dow[hi:hi + C.H_DAILY], 'hol': hdist[hi:hi + C.H_DAILY]}
    return d


pipe = BaseChronosPipeline.from_pretrained(a.model, device_map='cuda', torch_dtype=torch.float32)
if a.task == 'daily':
    if not a.zero:
        train = []
        for target in C.DAILY_TARGETS:
            x = W[target]
            for i in range(x.shape[0]):
                obs = np.flatnonzero(np.isfinite(x[i, :end_day]))
                if len(obs) >= 400: train.append(daily_input(target, i, int(obs[0]), end_day, False))
        print('training series', len(train), flush=True)
        pipe = pipe.fit(train, prediction_length=C.H_DAILY, finetune_mode=a.mode, context_length=a.ctx, learning_rate=a.lr, num_steps=a.steps,
                        batch_size=a.batch, output_dir=os.path.join(C.ROOT, 'runs', name), min_past=365, logging_steps=100)
        print('fine-tuned', f'{time.time() - t0:.0f}s', flush=True)
    for target in C.DAILY_TARGETS:
        x = W[target]; items = C.daily_items(W, target, a.split, fac); out = []
        for s in range(0, len(items), 1024):
            q, _ = pipe.predict_quantiles([daily_input(target, i, max(0, t - a.ctx), t, True) for i, t, _ in items[s:s + 1024]], prediction_length=C.H_DAILY,
                                          quantile_levels=[float(v) for v in C.Q], batch_size=256)
            out += [np.asarray(t.float().cpu()).reshape(-1, C.H_DAILY, 9)[0] for t in q]
        qf = np.stack(out); C.save_forecast(name, 'daily', target, a.split, qf, items)
        y = np.stack([x[i, t:t + C.H_DAILY] for i, t, _ in items]); print(name, 'daily', target, C.summarize(C.score(qf, y, np.array([it[2] for it in items]))), f'{time.time() - t0:.0f}s', flush=True)
else:
    end_q = int(np.flatnonzero(QL == ('2023Q4' if a.split == 'val' else '2024Q4'))[0]) + 1
    if not a.zero:
        train = [QM[v][i, :end_q] for v in C.QUARTERLY_TARGETS for i in range(QM[v].shape[0]) if np.isfinite(QM[v][i, :end_q]).sum() >= 12]
        print('training series', len(train), flush=True)
        pipe = pipe.fit(train, prediction_length=4, finetune_mode=a.mode, context_length=64, learning_rate=a.lr, num_steps=a.steps, batch_size=a.batch,
                        output_dir=os.path.join(C.ROOT, 'runs', name), min_past=8, logging_steps=100)
    for target in C.QUARTERLY_TARGETS:
        x = QM[target]; items = C.quarterly_items(QM, QL, target, a.split, fac); pairs = sorted({(i, o) for i, o, _, _ in items}); pos = {p: n for n, p in enumerate(pairs)}; out = []
        for s in range(0, len(pairs), 2048):
            q, _ = pipe.predict_quantiles([x[i, :o + 1] for i, o in pairs[s:s + 2048]], prediction_length=4, quantile_levels=[float(v) for v in C.Q], batch_size=256)
            out += [np.asarray(t.float().cpu()).reshape(-1, 4, 9)[0] for t in q]
        f4 = np.stack(out); qf = np.stack([f4[pos[(i, o)], h - 1] for i, o, h, _ in items])[:, None, :]
        C.save_forecast(name, 'quarterly', target, a.split, qf, items)
        y = np.array([x[i, o + h] for i, o, h, _ in items])[:, None]; print(name, 'quarterly', target, C.summarize(C.score(qf, y, np.array([it[3] for it in items]))), f'{time.time() - t0:.0f}s', flush=True)
