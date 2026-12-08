"""Classical per-series baselines with statsforecast (AutoETS and AutoTheta, weekly season) on the daily tasks,
and ETS without season on the quarterly tasks. Uses all CPU threads.
  python src/run_stats.py val"""
import os, sys, time
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C
from statsforecast import StatsForecast
from statsforecast.models import AutoETS, AutoTheta

split = sys.argv[1]; W = C.wide(); QM, QL = C.quarterly(W); fac = C.sample_facilities(len(W['ccn']))
LV = [20, 40, 60, 80]; t0 = time.time()


def run(series, H, models, season):
    """series: list of 1-d arrays (NaN filled by interpolation). Returns {model name: [n, H, 9]}."""
    rows = []
    for n, s in enumerate(series):
        s = pd.Series(s).interpolate(limit_direction='both').to_numpy()
        rows.append(pd.DataFrame({'unique_id': n, 'ds': np.arange(len(s)), 'y': s}))
    df = pd.concat(rows); sf = StatsForecast(models=models, freq=1, n_jobs=-1); f = sf.forecast(df=df, h=H, level=LV).sort_values(['unique_id', 'ds'])
    out = {}
    for m in models:
        a = m.alias; cols = [f'{a}-lo-80', f'{a}-lo-60', f'{a}-lo-40', f'{a}-lo-20', a, f'{a}-hi-20', f'{a}-hi-40', f'{a}-hi-60', f'{a}-hi-80']
        out[a] = f[cols].to_numpy(np.float32).reshape(len(series), H, 9)
    return out


for target in C.DAILY_TARGETS:
    x = W[target]; items = C.daily_items(W, target, split, fac)
    res = run([x[i, t - 730:t] for i, t, _ in items], C.H_DAILY, [AutoETS(season_length=7, alias='ets'), AutoTheta(season_length=7, alias='theta')], 7)
    y = np.stack([x[i, t:t + C.H_DAILY] for i, t, _ in items])
    for name, qf in res.items():
        C.save_forecast(name, 'daily', target, split, qf, items)
        print(name, 'daily', target, C.summarize(C.score(qf, y, np.array([it[2] for it in items]))), f'{time.time() - t0:.0f}s', flush=True)
for target in C.QUARTERLY_TARGETS:
    x = QM[target]; items = C.quarterly_items(QM, QL, target, split, fac); pairs = sorted({(i, o) for i, o, _, _ in items}); pos = {p: n for n, p in enumerate(pairs)}
    res = run([x[i, :o + 1][np.flatnonzero(np.isfinite(x[i, :o + 1]))[0]:] for i, o in pairs], 4, [AutoETS(season_length=1, alias='ets'), AutoTheta(season_length=1, alias='theta')], 1)
    y = np.array([x[i, o + h] for i, o, h, _ in items])[:, None]
    for name, f4 in res.items():
        qf = np.stack([f4[pos[(i, o)], h - 1] for i, o, h, _ in items])[:, None, :]
        C.save_forecast(name, 'quarterly', target, split, qf, items)
        print(name, 'quarterly', target, C.summarize(C.score(qf, y, np.array([it[3] for it in items]))), f'{time.time() - t0:.0f}s', flush=True)
