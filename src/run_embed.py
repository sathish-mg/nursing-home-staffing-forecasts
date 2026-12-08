"""Chronos-3 embeddings for the quarterly tasks: the adapter's input.
  python src/run_embed.py amazon/chronos-3-tiny train --all      python src/run_embed.py amazon/chronos-3-tiny val
For every facility-origin pair and target it embeds two views of the history, the quarterly series and the last 512 days of
the daily series, and keeps the model's last two tokens ([REG] and the forecast patch) of each: 2 x d_model numbers per view.
Writes data/emb/<split>__<target>.npz with pairs [n, 2] and emb_q, emb_d [n, 2 * d_model] (float16)."""
import argparse, os, sys, time
import numpy as np, torch
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C
from chronos import BaseChronosPipeline

ap = argparse.ArgumentParser(); ap.add_argument('model'); ap.add_argument('split'); ap.add_argument('--all', action='store_true'); ap.add_argument('--days', type=int, default=512)
a = ap.parse_args()
W = C.wide(); QM, QL = C.quarterly(W); fac = None if a.all else C.sample_facilities(len(W['ccn']))
dates = W['dates']; qid = dates.astype('datetime64[M]').astype(int) // 3; qid = qid - qid[0]; qend = np.array([np.flatnonzero(qid == q)[-1] for q in range(qid.max() + 1)])
with np.errstate(all='ignore'): daily = {'census': W['census'], 'hprd': W['total_hrs'] / W['census'], 'ctr_share': W['ctr_hrs'] / W['total_hrs']}
pipe = BaseChronosPipeline.from_pretrained(a.model, device_map='cuda', torch_dtype=torch.float32); t0 = time.time()
os.makedirs(os.path.join(C.ROOT, 'data/emb'), exist_ok=True)


def embed(series):
    out = []
    for s in range(0, len(series), 4096):
        e, _ = pipe.embed(series[s:s + 4096], batch_size=256)
        out += [np.asarray(t.float().cpu())[0, -2:, :].reshape(-1).astype(np.float16) for t in e]
    return np.stack(out)


for target in C.QUARTERLY_TARGETS:
    items = C.quarterly_items(QM, QL, target, a.split, fac); pairs = sorted({(i, o) for i, o, _, _ in items})
    eq = embed([QM[target][i, :o + 1].astype(np.float32) for i, o in pairs])
    ed = embed([daily[target][i, max(0, qend[o] + 1 - a.days):qend[o] + 1].astype(np.float32) for i, o in pairs])
    np.savez(os.path.join(C.ROOT, 'data/emb', f"{a.split}__{target}{'-all' if a.all else ''}.npz"), pairs=np.array(pairs), emb_q=eq, emb_d=ed)
    print(a.split, target, 'pairs', len(pairs), eq.shape, 'nan share', round(float(np.isnan(eq).mean()), 4), round(float(np.isnan(ed).mean()), 4), f'{time.time() - t0:.0f}s', flush=True)
