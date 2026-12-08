"""Shared task definitions and scoring. The protocol is fixed in README.md ("Protocol"); change it there first.

Arrays: `wide()` returns daily matrices [facility, day] (float32, NaN = missing) for census, total_hrs, ctr_hrs, rn_hrs.
Items:  `daily_items(split)` and `quarterly_items(split)` return the facility-origin pairs a model must forecast.
Scores: `score(q_forecast, y, scale)` returns per-item scaled quantile loss, MASE, coverage and the parts of WQL.
"""
import json, os
import numpy as np

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
Q = np.arange(0.1, 0.95, 0.1).round(1)                 # quantile levels 0.1 .. 0.9
H_DAILY, CTX_DAILY = 28, 2048
DAILY_TARGETS = ['census', 'total_hrs']
QUARTERLY_TARGETS = ['census', 'hprd', 'ctr_share']
SPLIT = {'train': ('2017-01-01', '2023-12-31'), 'val': ('2024-01-01', '2024-12-31'), 'test': ('2025-01-01', '2026-06-30'), 'pretest': ('2017-01-01', '2024-12-31')}   # pretest: every target before the test period, any origin (ownership analysis only)


def wide():
    """Daily matrices, built once from data/panel.parquet and cached in data/wide.npz."""
    path = os.path.join(ROOT, 'data/wide.npz')
    if not os.path.exists(path):
        import polars as pl
        p = pl.read_parquet(os.path.join(ROOT, 'data/panel.parquet'), columns=['ccn', 'state', 'date', 'census', 'total_hrs', 'ctr_hrs', 'rn_hrs'])
        ccn = np.array(sorted(p['ccn'].unique().to_list()))
        d0, d1 = p['date'].min(), p['date'].max()
        dates = np.arange(np.datetime64(d0), np.datetime64(d1) + 1)
        i = np.searchsorted(ccn, p['ccn'].to_numpy().astype(str)); j = (p['date'].to_numpy().astype('datetime64[D]') - dates[0]).astype(int)
        out = {}
        for v in ['census', 'total_hrs', 'ctr_hrs', 'rn_hrs']:
            m = np.full((len(ccn), len(dates)), np.nan, np.float32); m[i, j] = p[v].to_numpy(); out[v] = m
        bad_h = ~(out['total_hrs'] > 0); bad_c = ~(out['census'] > 0)      # cleaning rule: zero hours / zero census = missing
        for v in ['total_hrs', 'ctr_hrs', 'rn_hrs']: out[v][bad_h] = np.nan
        out['census'][bad_c] = np.nan
        st = dict(p.group_by('ccn').agg(pl.col('state').last()).iter_rows())
        np.savez(path, ccn=ccn, dates=dates, state=np.array([st[c] for c in ccn]), **out)
    z = np.load(path)
    return {k: z[k] for k in z.files}


def sample_facilities(n_fac, n=2000, seed=0):
    return np.sort(np.random.default_rng(seed).choice(n_fac, size=min(n, n_fac), replace=False))


def keep_item(i, t, frac):
    """Deterministic pseudo-random subsample of training items, the same in every script."""
    return ((int(i) * 1000003 + int(t) * 7919) % 1000) < frac * 1000


def daily_origins(W, split):
    """Index of the first day of each month whose 28-day horizon lies inside the split."""
    dates = W['dates']; lo, hi = (np.datetime64(x) for x in SPLIT[split])
    firsts = np.flatnonzero((dates.astype('datetime64[M]').astype('datetime64[D]') == dates))
    return np.array([t for t in firsts if dates[t] >= lo and t + H_DAILY - 1 < len(dates) and dates[t + H_DAILY - 1] <= hi])


def guard(split):
    """The test split is read only after the lock (LOCK.md) exists."""
    assert split != 'test' or os.path.exists(os.path.join(ROOT, 'LOCK.md')), 'test split is locked: write LOCK.md first (see README)'


def daily_items(W, target, split, fac=None):
    """(facility index, origin index, scale) for every eligible item. Scale = in-context 7-day seasonal naive MAE."""
    guard(split)
    x = W[target]; fac = np.arange(x.shape[0]) if fac is None else fac; items = []
    for t in daily_origins(W, split):
        if t < 730: continue
        ctx = x[fac, t - 730:t]; fut = x[fac, t:t + H_DAILY]
        ok = (np.isfinite(ctx).sum(1) >= 365) & (np.isfinite(fut).mean(1) >= 0.8)
        last = x[fac, t - 365:t]; prev = x[fac, t - 372:t - 7]
        with np.errstate(all='ignore'): scale = np.nanmean(np.abs(last - prev), 1)
        ok &= np.isfinite(scale) & (scale > 0)
        items += [(int(i), int(t), float(s)) for i, s in zip(fac[ok], scale[ok])]
    return items


def quarterly(W):
    """Quarterly matrices [facility, quarter]: mean census, hours per resident day, contract share. NaN unless 60+ days observed."""
    dates = W['dates']; qid = (dates.astype('datetime64[M]').astype(int) // 3); qid -= qid[0]
    nq = qid.max() + 1; n = W['census'].shape[0]
    out = {k: np.full((n, nq), np.nan, np.float32) for k in QUARTERLY_TARGETS}
    for q in range(nq):
        m = qid == q; c, h, k = W['census'][:, m], W['total_hrs'][:, m], W['ctr_hrs'][:, m]
        both = np.isfinite(c) & np.isfinite(h); nobs = both.sum(1); ok = nobs >= 60
        with np.errstate(all='ignore'):
            cs, hs, ks = np.where(both, c, 0).sum(1), np.where(both, h, 0).sum(1), np.where(both, k, 0).sum(1)
            out['census'][ok, q] = (cs / nobs)[ok]; out['hprd'][ok, q] = (hs / cs)[ok]; out['ctr_share'][ok, q] = (ks / hs)[ok]
    q0 = dates[0].astype('datetime64[M]').astype(int) // 3
    labels = np.array([f'{1970 + (q0 + q) // 4}Q{(q0 + q) % 4 + 1}' for q in range(nq)])
    return out, labels


def quarterly_items(QM, labels, target, split, fac=None):
    """(facility, origin quarter index o, horizon h 1..4, scale): target quarter o+h lies in the split; context is quarters <= o.
    Scale = mean absolute quarter-to-quarter change before the origin (needs 8+ observed quarters)."""
    guard(split)
    x = QM[target]; fac = np.arange(x.shape[0]) if fac is None else fac
    lo, hi = SPLIT[split][0][:4] + 'Q' + str((int(SPLIT[split][0][5:7]) - 1) // 3 + 1), SPLIT[split][1][:4] + 'Q' + str((int(SPLIT[split][1][5:7]) - 1) // 3 + 1)
    tq = [q for q in range(len(labels)) if lo <= labels[q] <= hi]; items = []
    for o in range(8, len(labels)):
        hs = [h for h in (1, 2, 3, 4) if o + h in tq]
        if not hs or (split != 'train' and labels[o] < lo and o + 1 not in tq): continue
        ctx = x[fac, :o + 1]
        with np.errstate(all='ignore'): scale = np.nanmean(np.abs(np.diff(ctx, axis=1)), 1)
        ok = (np.isfinite(ctx).sum(1) >= 8) & np.isfinite(ctx[:, -1]) & np.isfinite(scale) & (scale > 0)
        for h in hs:
            okh = ok & np.isfinite(x[fac, o + h])
            items += [(int(i), int(o), int(h), float(s)) for i, s in zip(fac[okh], scale[okh])]
    return items


def holidays(dates):
    """Signed days to the nearest holiday (clipped to +-7) and that holiday's id, for each date."""
    import pandas as pd
    from pandas.tseries.holiday import USFederalHolidayCalendar
    from dateutil.easter import easter
    d = pd.DatetimeIndex(dates); yrs = range(d[0].year - 1, d[-1].year + 2)
    hol = [(h, n) for h, n in USFederalHolidayCalendar().holidays(f'{yrs[0]}-01-01', f'{yrs[-1]}-12-31', return_name=True).items()]
    hol += [(pd.Timestamp(easter(y)), 'Easter') for y in yrs] + [(pd.Timestamp(y, 12, 24), 'Christmas Eve') for y in yrs] + [(pd.Timestamp(y, 12, 31), 'New Year Eve') for y in yrs]
    names = sorted({n for _, n in hol}); hd = np.array([h.to_datetime64() for h, _ in hol]).astype('datetime64[D]'); hid = np.array([names.index(n) for _, n in hol])
    diff = (np.asarray(dates)[:, None] - hd[None, :]).astype(int); k = np.abs(diff).argmin(1)
    return np.clip(diff[np.arange(len(dates)), k], -7, 7).astype(np.float32), hid[k].astype(np.float32)


def pinball(qf, y):
    """qf [..., 9], y [...]: mean over quantiles of 2 * pinball loss (equals absolute error when all quantiles coincide)."""
    d = y[..., None] - qf
    return (2 * np.maximum(Q * d, (Q - 1) * d)).mean(-1)


def score(qf, y, scale):
    """qf [n, H, 9], y [n, H] (NaN = not scored), scale [n]. Returns per-item arrays."""
    qf = np.sort(qf, -1); m = np.isfinite(y); pb = np.where(m, pinball(qf, np.nan_to_num(y)), 0.0)
    ae = np.where(m, np.abs(np.nan_to_num(y) - qf[..., 4]), 0.0); cnt = m.sum(1)
    cov = np.where(m, (y >= qf[..., 0]) & (y <= qf[..., 8]), False).sum(1) / cnt
    return {'sql': pb.sum(1) / cnt / scale, 'mase': ae.sum(1) / cnt / scale, 'cov80': cov,
            'pb_sum': pb.sum(1), 'abs_y_sum': np.where(m, np.abs(np.nan_to_num(y)), 0).sum(1)}


def summarize(s, fac=None, n_boot=0, seed=0):
    out = {'n': int(len(s['sql'])), 'sql': float(s['sql'].mean()), 'mase': float(s['mase'].mean()), 'cov80': float(s['cov80'].mean()),
           'wql': float(s['pb_sum'].sum() / s['abs_y_sum'].sum())}
    return out


def ratio_ci(a, b, fac, n_boot=1000, seed=0):
    """Ratio of mean losses a/b with a 95% interval from a bootstrap over facilities (a, b per-item arrays; fac per-item facility ids)."""
    u, inv = np.unique(fac, return_inverse=True); sa = np.bincount(inv, a); sb = np.bincount(inv, b)
    rng = np.random.default_rng(seed); idx = rng.integers(0, len(u), (n_boot, len(u)))
    r = sa[idx].sum(1) / sb[idx].sum(1)
    return float(a.sum() / b.sum()), float(np.quantile(r, 0.025)), float(np.quantile(r, 0.975))


def save_forecast(name, task, target, split, qf, items):
    d = os.path.join(ROOT, 'results', 'forecasts', split); os.makedirs(d, exist_ok=True)
    np.savez_compressed(os.path.join(d, f'{task}__{target}__{name}.npz'), qf=qf.astype(np.float32), items=np.array(items, dtype=np.float64))
