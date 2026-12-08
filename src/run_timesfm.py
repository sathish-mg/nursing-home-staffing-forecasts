"""Zero-shot TimesFM 3 baseline (run in .venv-tfm).   .venv-tfm/bin/python src/run_timesfm.py val [--all]
Same items and output files as run_zeroshot.py. Missing values: leading gaps dropped, inner gaps linearly interpolated."""
import argparse, os, sys, time
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C
import timesfm

ap = argparse.ArgumentParser(); ap.add_argument('split'); ap.add_argument('--all', action='store_true'); ap.add_argument('--tasks', default='daily,quarterly')
ap.add_argument('--model', default='google/timesfm-3.0-pytorch'); ap.add_argument('--ctx', type=int, default=C.CTX_DAILY)
a = ap.parse_args(); W = C.wide(); QM, QL = C.quarterly(W); fac = None if a.all else C.sample_facilities(len(W['ccn']))
name = 'timesfm-3' + ('-all' if a.all else ''); f = timesfm.TimesFM3Forecaster.from_pretrained(a.model, device='cuda'); t0 = time.time()


def fill(y):
    y = y.astype(np.float32); ok = np.isfinite(y); first = int(np.argmax(ok)); y, ok = y[first:], ok[first:]
    if not ok.all(): y = np.interp(np.arange(len(y)), np.flatnonzero(ok), y[ok]).astype(np.float32)
    return y


def predict(contexts, H):
    out = []
    for s in range(0, len(contexts), 256):
        out += [np.asarray(o.quantiles, np.float32) for o in f.predict_batch([fill(c) for c in contexts[s:s + 256]], H, return_quantiles=True)]
    return np.stack(out)


if 'daily' in a.tasks:
    for target in C.DAILY_TARGETS:
        x = W[target]; items = C.daily_items(W, target, a.split, fac)
        qf = predict([x[i, max(0, t - a.ctx):t] for i, t, _ in items], C.H_DAILY); C.save_forecast(name, 'daily', target, a.split, qf, items)
        y = np.stack([x[i, t:t + C.H_DAILY] for i, t, _ in items]); print(name, 'daily', target, C.summarize(C.score(qf, y, np.array([it[2] for it in items]))), f'{time.time() - t0:.0f}s', flush=True)
if 'quarterly' in a.tasks:
    for target in C.QUARTERLY_TARGETS:
        x = QM[target]; items = C.quarterly_items(QM, QL, target, a.split, fac); pairs = sorted({(i, o) for i, o, _, _ in items})
        f4 = predict([x[i, :o + 1] for i, o in pairs], 4); pos = {p: n for n, p in enumerate(pairs)}
        qf = np.stack([f4[pos[(i, o)], h - 1] for i, o, h, _ in items])[:, None, :]; C.save_forecast(name, 'quarterly', target, a.split, qf, items)
        y = np.array([x[i, o + h] for i, o, h, _ in items])[:, None]; print(name, 'quarterly', target, C.summarize(C.score(qf, y, np.array([it[3] for it in items]))), f'{time.time() - t0:.0f}s', flush=True)
