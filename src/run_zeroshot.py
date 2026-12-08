"""Zero-shot forecasts: naive baselines and pretrained Chronos models.
  python src/run_zeroshot.py naive val
  python src/run_zeroshot.py amazon/chronos-3-base val [--ctx 2048] [--tag name] [--no-cross]
Writes results/forecasts/<split>/<task>__<target>__<name>.npz with quantile forecasts for every eligible item
of the 2,000-facility gate sample (--all for every facility)."""
import argparse, os, sys, time
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C

ap = argparse.ArgumentParser(); ap.add_argument('model'); ap.add_argument('split'); ap.add_argument('--ctx', type=int, default=C.CTX_DAILY)
ap.add_argument('--tag'); ap.add_argument('--no-cross', action='store_true'); ap.add_argument('--all', action='store_true')
ap.add_argument('--frac', type=float, default=1.0, help='daily tasks: keep this share of items (same rule as run_gbm)'); ap.add_argument('--tasks', default='daily,quarterly'); ap.add_argument('--targets', default='', help='comma list; default all targets of each task'); ap.add_argument('--batch', type=int, default=128)
ap.add_argument('--cov', action='store_true', help='daily tasks: weekday and holiday distance as known covariates; census as a past covariate for hours')
ap.add_argument('--qdaily', action='store_true', help='quarterly tasks: forecast from the daily series and aggregate over the target quarter')
a = ap.parse_args()
W = C.wide(); QM, QL = C.quarterly(W)
fac = None if a.all else C.sample_facilities(len(W['ccn']))
name = (a.tag or a.model.split('/')[-1]) + ('-all' if a.all else '')


def groups(items, key):          # item indices grouped by origin
    g = {}
    for n, it in enumerate(items): g.setdefault(it[key], []).append(n)
    return g


def naive_daily(x, i, t):
    qf = np.empty((C.H_DAILY, 9), np.float32); hist = x[i, t - 400:t]
    for h in range(C.H_DAILY):
        lag = 7 * (h // 7 + 1); p = x[i, t + h - lag]
        if not np.isfinite(p): p = np.nanmean(x[i, t + h - 7 * np.arange(1, 9)])       # same weekday, last 8 weeks
        if not np.isfinite(p): p = np.nanmean(x[i, t - 730:t][np.isfinite(x[i, t - 730:t])][-28:])   # last 28 observed days
        e = hist[lag:] - hist[:-lag]; e = e[np.isfinite(e)]
        qf[h] = p + (np.quantile(e, C.Q) if len(e) > 20 else 0)
    return qf


def naive_quarterly(x, i, o, h):
    c = x[i, :o + 1]; e = c[h:] - c[:-h]; e = e[np.isfinite(e)]
    return c[-1] + (np.quantile(e, C.Q) if len(e) >= 4 else np.zeros(9))


pipe = None
if a.model != 'naive':
    import torch
    from chronos import BaseChronosPipeline
    pipe = BaseChronosPipeline.from_pretrained(a.model, device_map='cuda', torch_dtype=torch.float32)
    is3 = 'chronos-3' in a.model
    kw = dict(batch_size=a.batch)
    if is3 and a.no_cross: kw['cross_learning'] = False


def chronos(contexts, H, **extra):
    out = []
    for s in range(0, len(contexts), 2048):
        q, _ = pipe.predict_quantiles(contexts[s:s + 2048], prediction_length=H, quantile_levels=[float(v) for v in C.Q], **kw, **extra)
        out += [np.asarray(t.float().cpu()).reshape(1, -1, 9)[0] for t in q]
    return np.stack(out)


if a.cov:   # calendar for every day plus one horizon beyond the last
    ext = np.arange(W['dates'][0], W['dates'][-1] + C.H_DAILY + 1); hdist, _ = C.holidays(ext); dow = ((ext.astype(int) + 3) % 7).astype(np.float32)


def daily_input(target, i, t):
    lo = max(0, t - a.ctx); y = W[target][i, lo:t].astype(np.float32)
    if not a.cov: return y
    past = {'dow': dow[lo:t], 'hol': hdist[lo:t]}
    if target == 'total_hrs': past['census'] = W['census'][i, lo:t].astype(np.float32)
    return {'target': y, 'past_covariates': past, 'future_covariates': {'dow': dow[t:t + C.H_DAILY], 'hol': hdist[t:t + C.H_DAILY]}}


def quarterly_from_daily(target, items):
    """Forecast the mean of the daily series over the target quarter with Chronos-3's aggregate forecast (sum over those days / days)."""
    dates = W['dates']; qid = dates.astype('datetime64[M]').astype(int) // 3; qid = qid - qid[0]
    with np.errstate(all='ignore'): d = {'census': W['census'], 'hprd': W['total_hrs'] / W['census'], 'ctr_share': W['ctr_hrs'] / W['total_hrs']}[target]
    qf = np.empty((len(items), 9), np.float32); g = {}
    for n, (i, o, h, _) in enumerate(items): g.setdefault((o, h), []).append(n)
    for (o, h), idx in sorted(g.items()):
        e = int(np.flatnonzero(qid == o)[-1]) + 1; days = np.flatnonzero(qid == o + h) - e
        f = chronos([d[items[n][0], max(0, e - a.ctx):e].astype(np.float32) for n in idx], int(days[-1]) + 1, aggregation='sum', aggregation_indices=[int(v) for v in days])
        qf[idx] = f[:, 0, :] / len(days)
    return qf[:, None, :]


t0 = time.time()
if 'daily' in a.tasks:
    for target in [t for t in C.DAILY_TARGETS if not a.targets or t in a.targets.split(',')]:
        x = W[target]; items = [it for it in C.daily_items(W, target, a.split, fac) if a.frac >= 1 or C.keep_item(it[0], it[1], a.frac)]
        if pipe is None: qf = np.stack([naive_daily(x, i, t) for i, t, _ in items])
        else: qf = chronos([daily_input(target, i, t) for i, t, _ in items], C.H_DAILY)
        C.save_forecast(name, 'daily', target, a.split, qf, items)
        y = np.stack([x[i, t:t + C.H_DAILY] for i, t, _ in items]); s = C.score(qf, y, np.array([it[2] for it in items]))
        print(name, 'daily', target, C.summarize(s), f'{time.time() - t0:.0f}s', flush=True)
if 'quarterly' in a.tasks:
    for target in [t for t in C.QUARTERLY_TARGETS if not a.targets or t in a.targets.split(',')]:
        x = QM[target]; items = C.quarterly_items(QM, QL, target, a.split, fac)
        if pipe is None: qf = np.stack([naive_quarterly(x, i, o, h) for i, o, h, _ in items])[:, None, :]
        elif a.qdaily: qf = quarterly_from_daily(target, items)
        else:
            pairs = sorted({(i, o) for i, o, _, _ in items}); f4 = chronos([x[i, :o + 1].astype(np.float32) for i, o in pairs], 4); pos = {p: n for n, p in enumerate(pairs)}
            qf = np.stack([f4[pos[(i, o)], h - 1] for i, o, h, _ in items])[:, None, :]
        C.save_forecast(name, 'quarterly', target, a.split, qf, items)
        y = np.array([x[i, o + h] for i, o, h, _ in items])[:, None]; s = C.score(qf, y, np.array([it[3] for it in items]))
        byh = {h: round(float(s['sql'][[it[2] == h for it in items]].mean()), 4) for h in (1, 2, 3, 4)}
        print(name, 'quarterly', target, C.summarize(s), 'sql by horizon', byh, f'{time.time() - t0:.0f}s', flush=True)
