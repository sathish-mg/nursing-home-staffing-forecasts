"""Facility attributes that are known at forecast time, from public CMS files. Writes data/attrs.npz.

- SNF cost reports (fiscal years 2011-2024): beds, type of control, payer mix, occupancy, margin, contract-labour cost share.
  Arrays are [facility, fiscal year]; `at(year)` in run_gbm uses the report for the fiscal year ending two calendar years
  before the forecast origin, so a report is never used before it could have been published.
- Change of ownership (latest cumulative file): effective date of each change, per facility (the seller's CCN, which the
  facility keeps). Arrays are day indices into the panel calendar.
  python src/attributes.py"""
import glob, os, sys
import numpy as np, polars as pl
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C

W = C.wide(); ccn = W['ccn']; pos = {c: n for n, c in enumerate(ccn)}; years = np.arange(2011, 2025)
num = lambda d, c: pl.col(c).cast(pl.Float64, strict=False)
names = ['beds', 'control', 'medicare_share', 'medicaid_share', 'occupancy', 'margin', 'contract_cost_share', 'rural', 'revenue_per_day']
A = {k: np.full((len(ccn), len(years)), np.nan, np.float32) for k in names}
for f in sorted(glob.glob(os.path.join(C.ROOT, 'data/raw/snf_cost/*.csv.gz'))):
    d = pl.read_csv(f, infer_schema_length=0, encoding='utf8-lossy')
    d = d.select(
        ccn=pl.col('Provider CCN').str.strip_chars().str.zfill(6),
        end=pl.col('Fiscal Year End Date').str.strptime(pl.Date, '%m/%d/%Y', strict=False),
        begin=pl.col('Fiscal Year Begin Date').str.strptime(pl.Date, '%m/%d/%Y', strict=False),
        beds=num(d, 'Number of Beds'), control=num(d, 'Type of Control'), days=num(d, 'Total Days Total'), mcare=num(d, 'Total Days Title XVIII'),
        mcaid=num(d, 'Total Days Title XIX'), bed_days=num(d, 'Total Bed Days Available'), rev=num(d, 'Net Patient Revenue'), inc=num(d, 'Net Income'),
        ctr=num(d, 'Contract Labor'), sal=num(d, 'Total Salaries (adjusted)'), rural=(pl.col('Rural versus Urban') == 'R').cast(pl.Float64),
    ).filter(pl.col('end').is_not_null() & ((pl.col('end') - pl.col('begin')).dt.total_days() >= 300))       # full-year reports only
    d = d.with_columns(y=pl.col('end').dt.year()).sort('end').unique(subset=['ccn', 'y'], keep='last')
    for r in d.iter_rows(named=True):
        i = pos.get(r['ccn']); j = r['y'] - years[0]
        if i is None or not 0 <= j < len(years): continue
        g = lambda a, b: (a / b) if a is not None and b not in (None, 0) else np.nan
        A['beds'][i, j] = r['beds'] if r['beds'] else np.nan; A['control'][i, j] = r['control'] if r['control'] is not None else np.nan
        A['medicare_share'][i, j] = g(r['mcare'], r['days']); A['medicaid_share'][i, j] = g(r['mcaid'], r['days']); A['occupancy'][i, j] = g(r['days'], r['bed_days'])
        A['margin'][i, j] = np.clip(g(r['inc'], r['rev']), -2, 2); A['contract_cost_share'][i, j] = np.clip(g(r['ctr'], r['sal']), 0, 5)
        A['rural'][i, j] = r['rural'] if r['rural'] is not None else np.nan; A['revenue_per_day'][i, j] = np.clip(g(r['rev'], r['days']), 0, 5000)
f = sorted(glob.glob(os.path.join(C.ROOT, 'data/raw/snf_chow/*.csv.gz')))[-1]
c = pl.read_csv(f, infer_schema_length=0, encoding='utf8-lossy').select(
    ccn=pl.col('CCN - SELLER').str.strip_chars().str.zfill(6), buyer=pl.col('CCN - BUYER').str.strip_chars().str.zfill(6),
    date=pl.col('EFFECTIVE DATE').str.strptime(pl.Date, '%m/%d/%Y', strict=False), kind=pl.col('CHOW TYPE TEXT')).filter(pl.col('date').is_not_null())
d0 = W['dates'][0]; ev_i, ev_t = [], []
for r in c.iter_rows(named=True):
    i = pos.get(r['ccn'], pos.get(r['buyer']))
    if i is not None: ev_i.append(i); ev_t.append(int((np.datetime64(r['date']) - d0).astype(int)))
np.savez(os.path.join(C.ROOT, 'data/attrs.npz'), years=years, chow_fac=np.array(ev_i), chow_day=np.array(ev_t), **A)
print('facilities', len(ccn), {k: round(float(np.isfinite(v[:, -3]).mean()), 3) for k, v in A.items()}, '(share with a 2022 report)')
print('ownership changes', c.height, 'matched to a panel facility', len(ev_i), 'distinct facilities', len(set(ev_i)), 'date range', c['date'].min(), c['date'].max())
print('kinds', dict(c['kind'].value_counts().iter_rows()))
ev_t = np.array(ev_t); print('changes inside the panel calendar', int(((ev_t >= 0) & (ev_t < len(W['dates']))).sum()),
      'by year', {int(y): int((W['dates'][np.clip(ev_t, 0, len(W['dates']) - 1)].astype('datetime64[Y]').astype(int) + 1970 == y).sum()) for y in range(2017, 2027)})
