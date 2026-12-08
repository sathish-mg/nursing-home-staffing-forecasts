"""Pooled boosted trees (LightGBM, one model per quantile), trained on all facilities with targets up to the end of 2023
(plus 2024 when forecasting the test split), evaluated on the gate sample.
  python src/run_gbm.py daily val        python src/run_gbm.py quarterly val
The model predicts (y - base) / scale, the same scaling as the metric, from features in the same units."""
import os, sys, time
import numpy as np, lightgbm as lgb
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C

task, split = sys.argv[1], sys.argv[2]
ALL = bool(os.environ.get('ALL'))      # ALL=1: forecast every facility (saved with the -all suffix); default: the gate sample
frac = float(os.environ.get('TRAIN_FRAC', 0.15)); tag = os.environ.get('TAG', 'gbm') + ('-all' if ALL else '')
W = C.wide(); QM, QL = C.quarterly(W); fac = None if ALL else C.sample_facilities(len(W['ccn']))
state = np.unique(W['state'], return_inverse=True)[1].astype(np.float32)
P = dict(objective='quantile', learning_rate=0.05, num_leaves=127, min_data_in_leaf=200, feature_fraction=0.7, bagging_fraction=0.7,
         bagging_freq=1, lambda_l2=1.0, num_threads=int(os.environ.get("THREADS", 14)), verbose=-1, max_bin=255)
ROUNDS = int(os.environ.get('ROUNDS', 600))
P.update({k: (float(v) if '.' in v else int(v)) for k, v in (kv.split('=') for kv in os.environ.get('PARAMS', '').split(',') if kv)})   # PARAMS=num_leaves=63,learning_rate=0.03
ATTR = CHOW = None
if os.environ.get('ATTR'):
    ATTR = dict(np.load(os.path.join(C.ROOT, 'data/attrs.npz'))); CHOW = {}
    for i_, t_ in zip(ATTR['chow_fac'], ATTR['chow_day']): CHOW.setdefault(int(i_), []).append(int(t_))
    CHOW = {k: np.array(v) for k, v in CHOW.items()}


holidays = C.holidays


def fit_predict(Xtr, ytr, Xte, cat):
    out = np.empty((len(Xte), 9), np.float32)
    for k, q in enumerate(C.Q):
        m = lgb.train(dict(P, alpha=float(q)), lgb.Dataset(Xtr, ytr, categorical_feature=cat, free_raw_data=False), ROUNDS)
        out[:, k] = m.predict(Xte); print('  quantile', q, f'{time.time() - t0:.0f}s', flush=True)
    return out


def daily_features(target, items):
    """One row per item and horizon step. Returns X [n*28, F], base [n], scale [n]."""
    x = W[target]; other = W['total_hrs' if target == 'census' else 'census']; ctr = W['ctr_hrs']
    dates = W['dates']; hdist, hid = holidays(dates); dow = ((dates.astype(int) + 3) % 7).astype(np.float32)   # 1970-01-01 was a Thursday
    I = np.array([it[0] for it in items]); T = np.array([it[1] for it in items]); S = np.array([it[2] for it in items], np.float32)
    n = len(items); H = C.H_DAILY; win = lambda a, lo, hi: a[I[:, None], T[:, None] + np.arange(lo, hi)[None, :]]
    with np.errstate(all='ignore'):
        last56 = win(x, -56, 0); base = np.nanmean(last56[:, -28:], 1)
        for k in np.flatnonzero(~np.isfinite(base)):                       # no data in the last 28 days: use the last 28 observed days
            h = x[I[k], T[k] - 730:T[k]]; base[k] = h[np.isfinite(h)][-28:].mean()
        z = (last56 - base[:, None]) / S[:, None]      # [n, 56]
        yr = win(x, -392, -336 + H); yr_base = np.nanmean(yr[:, :28], 1); yr_z = (yr[:, 28:28 + H] - yr_base[:, None]) / S[:, None]   # same days last year (364 back)
        o56 = win(other, -56, 0); ob = np.nanmean(o56[:, -28:], 1)
        per = [np.log(base), np.log(S), S / base, (np.nanmean(last56[:, :28], 1) - base) / S, (np.nanmean(last56[:, -7:], 1) - base) / S,
               (np.nanmean(win(x, -365, 0), 1) - base) / S, np.nanstd(last56[:, -28:], 1) / S, np.isfinite(last56[:, -28:]).mean(1),
               np.nanmean(o56[:, -7:], 1) / ob, np.nanmean(o56[:, :28], 1) / ob, np.log(ob),
               np.nansum(win(ctr, -90, 0), 1) / np.nansum(win(W['total_hrs'], -90, 0), 1), state[I], dow[T]]
        wk = np.nanmean(z.reshape(n, 8, 7), 1); wk4 = np.nanmean(z[:, 28:].reshape(n, 4, 7), 1)                         # mean by weekday position
    per = np.stack(per, 1).astype(np.float32); X = np.empty((n, H, per.shape[1] + 28 + 9), np.float32)
    X[:, :, :per.shape[1]] = per[:, None, :]; X[:, :, per.shape[1]:per.shape[1] + 28] = z[:, None, 28:]
    c = per.shape[1] + 28; hh = np.arange(H); td = T[:, None] + hh[None, :]
    X[:, :, c] = hh[None, :]; X[:, :, c + 1] = dow[td]; X[:, :, c + 2] = hdist[td]; X[:, :, c + 3] = hid[td]
    X[:, :, c + 4] = wk[:, hh % 7]; X[:, :, c + 5] = wk4[:, hh % 7]; X[:, :, c + 6] = z[:, 28 + (hh % 7) + 21]              # same weekday: 8-week mean, 4-week mean, last week
    X[:, :, c + 7] = yr_z; X[:, :, c + 8] = dates[td].astype('datetime64[M]').astype(int) % 12
    return X.reshape(n * H, -1), base, S, [per.shape[1] - 2, c + 3]


def quarterly_features(target, items):
    I = np.array([it[0] for it in items]); O = np.array([it[1] for it in items]); Hh = np.array([it[2] for it in items]); S = np.array([it[3] for it in items], np.float32)
    x = QM[target]; base = x[I, O]; cols = [Hh, (O + Hh) % 4, state[I], np.log(S), base]
    dates = W['dates']; qid = dates.astype('datetime64[M]').astype(int) // 3; qid = qid - qid[0]; qend = np.array([np.flatnonzero(qid == q)[-1] for q in range(qid.max() + 1)])
    with np.errstate(all='ignore'):
        for k in range(1, 9): cols.append((x[I, np.maximum(O - k, 0)] - base) / S * (O - k >= 0))
        for v in C.QUARTERLY_TARGETS:
            m = QM[v]; b = m[I, O]; cols += [b, m[I, np.maximum(O - 1, 0)] - b, m[I, np.maximum(O - 4, 0)] - b]
            st = np.full((int(state.max()) + 1, m.shape[1]), np.nan, np.float32)                                         # state mean of the last quarter's change
            d1 = np.diff(m, axis=1, prepend=np.nan)
            for s in range(st.shape[0]): st[s] = np.nanmean(d1[state == s], 0)
            cols.append(st[state[I].astype(int), O])
        e = qend[O] + 1                                                                                                  # momentum inside the origin quarter, from daily data
        cen = W['census']; hrs = W['total_hrs']; ctr = W['ctr_hrs']; w = lambda a, lo: a[I[:, None], e[:, None] + np.arange(lo, 0)[None, :]]
        c28, c90, h28, h90, k28 = w(cen, -28), w(cen, -90), w(hrs, -28), w(hrs, -90), w(ctr, -28)
        cols += [np.nanmean(c28, 1) / np.nanmean(c90, 1), np.nanmean(h28, 1) / np.nanmean(h90, 1), np.nansum(h28, 1) / np.nansum(c28, 1), np.nansum(k28, 1) / np.nansum(h28, 1),
                 np.nanmean(c28[:, -7:], 1) / np.nanmean(c90, 1), np.isfinite(c90).mean(1)]
        cur = {'census': np.nanmean(c28, 1), 'hprd': np.nansum(h28, 1) / np.nansum(c28, 1), 'ctr_share': np.nansum(k28, 1) / np.nansum(h28, 1)}[target]
        cols.append((cur - base) / S)
        if ATTR is not None:                                                                                             # facility attributes known at the origin (see attributes.py)
            yr = dates[qend[O]].astype('datetime64[Y]').astype(int) + 1970 - 2 - int(ATTR['years'][0]); ok = (yr >= 0) & (yr < len(ATTR['years'])); yr = np.clip(yr, 0, len(ATTR['years']) - 1)
            for k in ('beds', 'control', 'medicare_share', 'medicaid_share', 'occupancy', 'margin', 'contract_cost_share', 'rural', 'revenue_per_day'):
                cols.append(np.where(ok, ATTR[k][I, yr], np.nan))
            cols.append(QM['census'][I, O] / np.where(ok, ATTR['beds'][I, yr], np.nan))                                  # current occupancy against licensed beds
            since = np.full(len(I), np.nan, np.float32); cnt = np.zeros(len(I), np.float32)                              # ownership changes effective 180+ days before the origin
            for n in range(len(I)):
                ev = CHOW.get(int(I[n]))
                if ev is not None:
                    past = ev[ev <= qend[O[n]] - 180]
                    if len(past): since[n] = qend[O[n]] - past.max(); cnt[n] = len(past)
            cols += [since, cnt]
    return np.stack(cols, 1).astype(np.float32), base, S, [1, 2]


def stack_cols(task, target, items, splits, base, S):
    """Chronos-3 quantile forecasts for the same items, in the model's units, as extra features (STACK=name1,name2).
    Quarterly: 9 columns per model and item. Daily: 9 columns per model and item-day (rows in item-then-day order)."""
    out = []
    for name in [n for n in os.environ.get('STACK', '').split(',') if n]:
        look = {}
        for sp in splits:
            for suffix in ('-all', ''):          # every-facility file (may hold a subsample of items) and the gate-sample file
                f = os.path.join(C.ROOT, 'results/forecasts', sp, f'{task}__{target}__{name}{suffix}.npz')
                if os.path.exists(f):
                    z = np.load(f); look.update({tuple(int(v) for v in it[:-1]): q for it, q in zip(z['items'], z['qf'])})
        H = C.H_DAILY if task == 'daily' else 1
        q = np.array([look.get(tuple(int(v) for v in it[:-1]), np.full((H, 9), np.nan, np.float32)) for it in items])
        print('  stack', name, 'matched', round(float(np.isfinite(q[:, 0, 4]).mean()), 3), flush=True)
        out.append(((q - base[:, None, None]) / S[:, None, None]).reshape(len(items) * H, 9))
    return np.concatenate(out, 1).astype(np.float32) if out else np.empty((len(items) * (C.H_DAILY if task == 'daily' else 1), 0), np.float32)


_PCA = {}


def emb_cols(target, items, splits):
    """Chronos-3 embeddings of each item's history (run_embed.py), reduced to EMB_DIM principal components fitted on the
    training period. EMB=q,d picks the views: q = quarterly series, d = last 512 days of the daily series."""
    views = [v for v in os.environ.get('EMB', '').split(',') if v]; k = int(os.environ.get('EMB_DIM', 32))
    if not views: return np.empty((len(items), 0), np.float32)
    path = lambda sp: next(f for f in (os.path.join(C.ROOT, 'data/emb', f'{sp}__{target}{sfx}.npz') for sfx in ('-all', '')) if os.path.exists(f))
    if target not in _PCA:
        z = np.load(path('train')); sub = np.random.default_rng(0).choice(len(z['pairs']), min(60000, len(z['pairs'])), replace=False); _PCA[target] = {}
        for v in views:
            e = np.nan_to_num(z['emb_' + v][np.sort(sub)].astype(np.float32)); mu = e.mean(0); _PCA[target][v] = (mu, np.linalg.svd(e - mu, full_matrices=False)[2][:k])
    out = np.full((len(items), k * len(views)), np.nan, np.float32); key = [(i, o) for i, o, _, _ in items]
    for sp in splits:
        z = np.load(path(sp)); row = {(int(i), int(o)): n for n, (i, o) in enumerate(z['pairs'])}
        idx = np.array([row.get(p, -1) for p in key]); hit = idx >= 0
        for j, v in enumerate(views):
            mu, comp = _PCA[target][v]; e = z['emb_' + v]
            for s0 in range(0, int(hit.sum()), 200000):
                sel = np.flatnonzero(hit)[s0:s0 + 200000]; out[sel, j * k:(j + 1) * k] = (np.nan_to_num(e[idx[sel]].astype(np.float32)) - mu) @ comp.T
    print('  embeddings', views, 'matched', round(float(np.isfinite(out[:, 0]).mean()), 3), flush=True)
    return out


def fit_calibrated(Xtr, ytr, ttr, gtr, Xte, gte, cat):
    """With CALIB=1: hold out the last year of training targets, fit on the rest, and learn one additive offset per quantile
    and horizon group so that each quantile has its nominal coverage there; then refit on all rows and add the offsets."""
    if not os.environ.get('CALIB'): return fit_predict(Xtr, ytr, Xte, cat)
    cal = ttr >= np.quantile(np.unique(ttr), 1 - float(os.environ.get('CALIB_SHARE', 0.2)))   # most recent target periods
    pc = fit_predict(Xtr[~cal], ytr[~cal], Xtr[cal], cat); off = {}
    for g in np.unique(gte):
        m = gtr[cal] == g; off[g] = np.array([np.quantile(ytr[cal][m] - pc[m, k], q) for k, q in enumerate(C.Q)]) if m.sum() > 200 else np.zeros(9)
    if os.environ.get('CALIB') == 'spread': off = {g: v - v[4] for g, v in off.items()}      # widen or narrow the intervals, leave the median alone
    print('  calibration rows', int(cal.sum()), 'offsets by group', {int(g): np.round(v[[0, 4, 8]], 3).tolist() for g, v in off.items()}, flush=True)
    return fit_predict(Xtr, ytr, Xte, cat) + np.stack([off[g] for g in gte])


t0 = time.time(); tr_splits = ['train'] + (['val'] if split == 'test' else []); rng = np.random.default_rng(0)
if task == 'daily':
    for target in os.environ.get('TARGETS', ','.join(C.DAILY_TARGETS)).split(','):
        tr = [it for s in tr_splits for it in C.daily_items(W, target, s) if C.keep_item(it[0], it[1], frac)]
        te = C.daily_items(W, target, split, fac); x = W[target]
        Xtr, btr, str_, cat = daily_features(target, tr); ytr = np.stack([x[i, t:t + C.H_DAILY] for i, t, _ in tr])
        ytr = ((ytr - btr[:, None]) / str_[:, None]).reshape(-1); keep = np.isfinite(ytr) & (np.abs(ytr) < 50)
        Xte, bte, ste, _ = daily_features(target, te); print(target, 'train rows', int(keep.sum()), 'test rows', len(Xte), f'{time.time() - t0:.0f}s', flush=True)
        Xtr = np.hstack([Xtr, stack_cols('daily', target, tr, tr_splits, btr, str_)]); Xte = np.hstack([Xte, stack_cols('daily', target, te, [split], bte, ste)])
        ttr = np.repeat([t for _, t, _ in tr], C.H_DAILY); wk = np.tile(np.arange(C.H_DAILY) // 7, len(tr)); wke = np.tile(np.arange(C.H_DAILY) // 7, len(te))
        qf = fit_calibrated(Xtr[keep], ytr[keep], ttr[keep], wk[keep], Xte, wke, cat).reshape(len(te), C.H_DAILY, 9) * ste[:, None, None] + bte[:, None, None]
        C.save_forecast(tag, 'daily', target, split, qf, te)
        y = np.stack([x[i, t:t + C.H_DAILY] for i, t, _ in te]); print(tag, 'daily', target, C.summarize(C.score(qf, y, ste)), flush=True)
else:
    for target in os.environ.get('TARGETS', ','.join(C.QUARTERLY_TARGETS)).split(','):
        tr = [it for s in tr_splits for it in C.quarterly_items(QM, QL, target, s) if QL[it[1]] >= os.environ.get('MIN_ORIGIN', '')]; te = C.quarterly_items(QM, QL, target, split, fac); x = QM[target]
        Xtr, btr, str_, cat = quarterly_features(target, tr); ytr = (np.array([x[i, o + h] for i, o, h, _ in tr]) - btr) / str_; keep = np.isfinite(ytr) & (np.abs(ytr) < 50)
        Xte, bte, ste, _ = quarterly_features(target, te); print(target, 'train rows', int(keep.sum()), 'test rows', len(Xte), flush=True)
        Xtr = np.hstack([Xtr, stack_cols('quarterly', target, tr, tr_splits, btr, str_)]); Xte = np.hstack([Xte, stack_cols('quarterly', target, te, [split], bte, ste)])
        Xtr = np.hstack([Xtr, emb_cols(target, tr, tr_splits)]); Xte = np.hstack([Xte, emb_cols(target, te, [split])])
        ttr = np.array([o + h for _, o, h, _ in tr]); gtr = np.array([h for _, _, h, _ in tr]); gte = np.array([h for _, _, h, _ in te])
        qf = (fit_calibrated(Xtr[keep], ytr[keep], ttr[keep], gtr[keep], Xte, gte, cat) * ste[:, None] + bte[:, None])[:, None, :]
        C.save_forecast(tag, 'quarterly', target, split, qf, te)
        y = np.array([x[i, o + h] for i, o, h, _ in te])[:, None]; s = C.score(qf, y, ste)
        byh = {h: round(float(s['sql'][[it[2] == h for it in te]].mean()), 4) for h in (1, 2, 3, 4)}
        print(tag, 'quarterly', target, C.summarize(s), 'sql by horizon', byh, flush=True)
