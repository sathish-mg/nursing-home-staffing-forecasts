"""Buyer type of each change of owner (specification in README.md, 'buyer types', 8 Dec 2026). Writes data/buyer_types.npz:
fac, day (as in data/attrs.npz) and one boolean array per group. Aggregate use only.
  python src/buyer_types.py"""
import glob, os, sys
import numpy as np, polars as pl
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C

W = C.wide(); pos = {c: n for n, c in enumerate(W['ccn'])}; d0 = W['dates'][0]
rd = lambda f: pl.read_csv(f, infer_schema_length=0, encoding='utf8-lossy')
date = lambda c: pl.coalesce(pl.col(c).str.strptime(pl.Date, '%m/%d/%Y', strict=False), pl.col(c).str.strptime(pl.Date, '%Y-%m-%d', strict=False))
FLAGS = {'pe': 'PRIVATE EQUITY COMPANY - OWNER', 'reit': 'REIT - OWNER', 'investment': 'INVESTMENT FIRM - OWNER',
         'acquisition': 'CREATED FOR ACQUISITION - OWNER', 'forprofit': 'FOR PROFIT - OWNER', 'nonprofit': 'NON PROFIT - OWNER'}
owners = []
files = sorted(glob.glob(os.path.join(C.ROOT, 'data/raw/snf_all_owners/*.csv.gz'))) + sorted(glob.glob(os.path.join(C.ROOT, 'data/raw/snf_chow_owner/*.csv.gz')))[-1:]
for f in files:
    o = rd(f)
    owners.append(o.select(assoc=pl.col('ASSOCIATE ID').str.strip_chars(), since=date('ASSOCIATION DATE - OWNER'),
                           **{k: (pl.col(v) == 'Y') if v in o.columns else pl.lit(False) for k, v in FLAGS.items()}))
O = pl.concat(owners)
c = rd(sorted(glob.glob(os.path.join(C.ROOT, 'data/raw/snf_chow/*.csv.gz')))[-1]).select(
    ccn=pl.col('CCN - SELLER').str.strip_chars().str.zfill(6), buyer=pl.col('CCN - BUYER').str.strip_chars().str.zfill(6),
    date=pl.col('EFFECTIVE DATE').str.strptime(pl.Date, '%m/%d/%Y', strict=False), assoc=pl.col('ASSOCIATE ID - BUYER').str.strip_chars()).filter(pl.col('date').is_not_null())
j = c.with_row_index('row').join(O, on='assoc', how='left')
j = j.with_columns(count=pl.col('since').is_not_null() & (pl.col('since') <= pl.col('date') + pl.duration(days=365)))
g = j.group_by('row').agg(found=pl.col('count').any(), **{k: (pl.col(k) & pl.col('count')).any() for k in FLAGS}).sort('row')
c = c.with_row_index('row').join(g, on='row', how='left').sort('row')
fac, day, out = [], [], {k: [] for k in list(FLAGS) + ['unclassified']}
for r in c.iter_rows(named=True):
    i = pos.get(r['ccn'], pos.get(r['buyer']))
    if i is None: continue
    fac.append(i); day.append(int((np.datetime64(r['date']) - d0).astype(int)))
    for k in FLAGS: out[k].append(bool(r[k]))
    out['unclassified'].append(not r['found'])
out = {k: np.array(v) for k, v in out.items()}
out['nonprofit'] = out['nonprofit'] & ~out['forprofit']
np.savez(os.path.join(C.ROOT, 'data/buyer_types.npz'), fac=np.array(fac), day=np.array(day), **out)
inpanel = (np.array(day) >= 0) & (np.array(day) < len(W['dates']))
print('changes', c.height, 'matched', len(fac), 'in panel', int(inpanel.sum()), {k: int(v[inpanel].sum()) for k, v in out.items()})
