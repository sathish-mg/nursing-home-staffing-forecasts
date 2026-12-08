"""Build the facility-day panel from the raw PBJ daily nurse staffing files.
Step 1 (on the US box, where the raw files are):  python3 build_panel.py convert <raw-dir> <out-dir>   one parquet per quarter
Step 2 (anywhere):                                python3 build_panel.py combine <parquet-dir>        data/panel.parquet and results/panel_counts.json
Hours follow the CMS groupings: RN = RN + RN admin + director of nursing; LPN = LPN + LPN admin;
aide = CNA + nurse aide in training + medication aide; total = RN + LPN + aide. `ctr` = contract (agency) hours."""
import glob, json, os, sys
import polars as pl
root = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
roles = {'rn': ['rndon', 'rnadmin', 'rn'], 'lpn': ['lpnadmin', 'lpn'], 'aide': ['cna', 'natrn', 'medaide']}
mode, src = sys.argv[1], sys.argv[2]
for f in (sorted(glob.glob(os.path.join(src, '*.csv.gz'))) if mode == 'convert' else []):
    df = pl.read_csv(f, infer_schema_length=0, encoding='utf8-lossy')
    # Column names changed over the years (hrs_rn_donadmin / Hrs_RNDON, hrs_na_trn / Hrs_NAtrn) and one file lacks a contract column.
    canon = lambda c: c.lower().strip().replace('_', '').replace('hrsrndonadmin', 'hrsrndon')
    seen, names = set(), {}
    for c in df.columns:   # 2017Q2 carries both hrs_rndon and hrs_rn_donadmin: keep the first, set the other aside
        k = canon(c); names[c] = k if k not in seen else k + '_dup' + str(len(seen)); seen.add(k)
    df = df.rename(names)
    num = lambda c: pl.col(c).cast(pl.Float32, strict=False).fill_null(0)
    def ctr(p):   # contract hours: the reported column, else total minus employee hours
        if f'hrs{p}ctr' in df.columns: return num(f'hrs{p}ctr')
        return (num(f'hrs{p}') - num(f'hrs{p}emp')).clip(lower_bound=0)
    cols = {}
    for role, parts in roles.items():
        cols[f'{role}_hrs'] = sum(num(f'hrs{p}') for p in parts)
        cols[f'{role}_ctr'] = sum(ctr(p) for p in parts)
    out = df.select(
        pl.col('provnum').str.strip_chars().alias('ccn'), pl.col('state'), pl.col('countyfips').alias('county_fips'),
        pl.col('workdate').str.strptime(pl.Date, '%Y%m%d', strict=False).alias('date'),
        pl.col('mdscensus').cast(pl.Float32, strict=False).alias('census'), **cols,
    ).with_columns(total_hrs=pl.col('rn_hrs') + pl.col('lpn_hrs') + pl.col('aide_hrs'),
                   ctr_hrs=pl.col('rn_ctr') + pl.col('lpn_ctr') + pl.col('aide_ctr')).drop('rn_ctr', 'lpn_ctr', 'aide_ctr')
    print(os.path.basename(f), out.height, out['ccn'].n_unique(), out['date'].min(), out['date'].max(), 'null dates', out['date'].null_count(), flush=True)
    os.makedirs(sys.argv[3], exist_ok=True); out.write_parquet(os.path.join(sys.argv[3], os.path.basename(f).replace('.csv.gz', '.parquet')), compression='zstd')
if mode == 'convert': sys.exit()
frames = [pl.read_parquet(f) for f in sorted(glob.glob(os.path.join(src, '*.parquet')))]
p = pl.concat(frames).filter(pl.col('ccn').is_not_null() & pl.col('date').is_not_null())   # a few files end with an empty row
p = p.unique(subset=['ccn', 'date'], keep='last').sort('ccn', 'date')
os.makedirs(os.path.join(root, 'data'), exist_ok=True); os.makedirs(os.path.join(root, 'results'), exist_ok=True)
p.write_parquet(os.path.join(root, 'data/panel.parquet'), compression='zstd')
q = p.with_columns(q=pl.col('date').dt.year().cast(pl.Utf8) + 'Q' + pl.col('date').dt.quarter().cast(pl.Utf8))
per_fac = p.group_by('ccn').agg(n=pl.len(), first=pl.col('date').min(), last=pl.col('date').max())
counts = {
    'rows': p.height, 'facilities': per_fac.height, 'first_date': str(p['date'].min()), 'last_date': str(p['date'].max()),
    'facilities_by_quarter': dict(q.group_by('q').agg(pl.col('ccn').n_unique()).sort('q').iter_rows()),
    'days_per_facility_quantiles': {str(k): float(per_fac['n'].quantile(k)) for k in (0.05, 0.25, 0.5, 0.75, 0.95)},
    'facilities_present_first_to_last_quarter': int(per_fac.filter((pl.col('first') == p['date'].min()) & (pl.col('last') == p['date'].max())).height),
    'zero_total_hours_days': int(p.filter(pl.col('total_hrs') == 0).height), 'zero_or_null_census_days': int(p.filter(pl.col('census').is_null() | (pl.col('census') <= 0)).height),
    'contract_share_of_hours_by_year': dict(p.group_by(pl.col('date').dt.year().alias('y')).agg((pl.col('ctr_hrs').sum() / pl.col('total_hrs').sum()).round(4)).sort('y').iter_rows()),
}
json.dump(counts, open(os.path.join(root, 'results/panel_counts.json'), 'w'), indent=1, default=str); print(json.dumps(counts, indent=1, default=str))
