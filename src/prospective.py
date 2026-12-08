"""Prospective round: quarterly forecasts from origin 2026Q2 (data to 30 Jun 2026) for 2026Q3 to 2027Q2, made before CMS
publishes those quarters. The locked scripts are used unchanged: this file pads the panel with empty future days, adds a
'prospective' split whose items need no observed target, and runs them.
  python src/prospective.py zeroshot amazon/chronos-3-tiny --all             (any run_zeroshot.py arguments; split is added)
  python src/prospective.py model final      python src/prospective.py model trees
The tree models are refit on every target to 2026Q2 (train, val and test periods) with the settings in LOCK.md.
Forecasts go to results/forecasts/prospective/."""
import os, runpy, sys
import numpy as np
SRC = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, SRC)
import common as C

ORIGIN, PAD = '2026Q2', 366
C.SPLIT['prospective'] = ('2026-07-01', '2027-06-30')
_wide, _qitems, _score = C.wide, C.quarterly_items, C.score


def wide():
    W = _wide(); nd = len(W['dates'])
    assert str(W['dates'][-1]) == '2026-06-30', W['dates'][-1]
    W['dates'] = np.concatenate([W['dates'], W['dates'][-1] + np.arange(1, PAD + 1)])
    for k, v in list(W.items()):
        if isinstance(v, np.ndarray) and v.ndim == 2 and v.shape[1] == nd: W[k] = np.concatenate([v, np.full((v.shape[0], PAD), np.nan, v.dtype)], 1)
    return W


def quarterly_items(QM, labels, target, split, fac=None):
    """Prospective split: one origin (2026Q2), horizons 1 to 4, the same context rules as the other splits, no target needed."""
    if split != 'prospective': return _qitems(QM, labels, target, split, fac)
    x = QM[target]; fac = np.arange(x.shape[0]) if fac is None else fac; o = int(np.flatnonzero(labels == ORIGIN)[0]); ctx = x[fac, :o + 1]
    with np.errstate(all='ignore'): scale = np.nanmean(np.abs(np.diff(ctx, axis=1)), 1)
    ok = (np.isfinite(ctx).sum(1) >= 8) & np.isfinite(ctx[:, -1]) & np.isfinite(scale) & (scale > 0)
    return [(int(i), o, h, float(s)) for h in (1, 2, 3, 4) for i, s in zip(fac[ok], scale[ok])]


def score(qf, y, scale):           # no targets yet: report nothing
    n = len(qf); z = np.full(n, np.nan)
    return {'sql': z, 'mase': z, 'cov80': z, 'pb_sum': z, 'abs_y_sum': np.ones(n)}


C.wide, C.quarterly_items, C.score = wide, quarterly_items, score
mode = sys.argv[1]
if mode == 'zeroshot':
    sys.argv = ['run_zeroshot.py'] + sys.argv[2:3] + ['prospective', '--tasks', 'quarterly'] + sys.argv[3:]
    runpy.run_path(os.path.join(SRC, 'run_zeroshot.py'), run_name='__main__')
    sys.exit()

# mode == 'model': the definitions of run_gbm.py, unchanged, then its quarterly loop with training on every split to 2026Q2
which = sys.argv[2]; assert which in ('final', 'trees')
os.environ.update(ALL='1', ATTR='1', TAG=which, THREADS=os.environ.get('THREADS', '16'))
os.environ.pop('STACK', None)
if which == 'final': os.environ['STACK'] = 'chronos-3-tiny,chronos-3-mini-qdaily'
src = open(os.path.join(SRC, 'run_gbm.py')).read(); head = src[:src.index('t0 = time.time(); tr_splits')]
sys.argv = ['run_gbm.py', 'quarterly', 'prospective']; G = {'__name__': 'run_gbm_head', '__file__': os.path.join(SRC, 'run_gbm.py')}
exec(compile(head, 'run_gbm.py', 'exec'), G)
import time
G['t0'] = time.time(); QM, QL, W = G['QM'], G['QL'], G['W']; tr_splits = ['train', 'val', 'test']
SETTINGS = {'census': dict(CALIB='spread', MIN_ORIGIN='2021Q2'), 'hprd': dict(CALIB='spread'), 'ctr_share': {}}     # LOCK.md
for target, env in SETTINGS.items():
    for k in ('CALIB', 'MIN_ORIGIN'): os.environ.pop(k, None)
    os.environ.update(env)
    tr = [it for s in tr_splits for it in C.quarterly_items(QM, QL, target, s) if QL[it[1]] >= os.environ.get('MIN_ORIGIN', '')]
    te = C.quarterly_items(QM, QL, target, 'prospective'); x = QM[target]
    Xtr, btr, str_, cat = G['quarterly_features'](target, tr); ytr = (np.array([x[i, o + h] for i, o, h, _ in tr]) - btr) / str_; keep = np.isfinite(ytr) & (np.abs(ytr) < 50)
    Xte, bte, ste, _ = G['quarterly_features'](target, te); print(which, target, 'train rows', int(keep.sum()), 'forecast rows', len(Xte), flush=True)
    Xtr = np.hstack([Xtr, G['stack_cols']('quarterly', target, tr, tr_splits, btr, str_)]); Xte = np.hstack([Xte, G['stack_cols']('quarterly', target, te, ['prospective'], bte, ste)])
    print('  missing stack features: train', float(np.isnan(Xtr[:, -18:]).all(1).mean()) if which == 'final' else 0, 'forecast', float(np.isnan(Xte[:, -18:]).all(1).mean()) if which == 'final' else 0, flush=True)
    ttr = np.array([o + h for _, o, h, _ in tr]); gtr = np.array([h for _, _, h, _ in tr]); gte = np.array([h for _, _, h, _ in te])
    qf = (G['fit_calibrated'](Xtr[keep], ytr[keep], ttr[keep], gtr[keep], Xte, gte, cat) * ste[:, None] + bte[:, None])[:, None, :]
    C.save_forecast(which + '-all', 'quarterly', target, 'prospective', qf, te)
    print(which, target, 'saved', len(te), 'forecasts; median by horizon', {h: round(float(np.median(qf[[it[2] == h for it in te], 0, 4])), 4) for h in (1, 2, 3, 4)}, flush=True)
