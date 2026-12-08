"""Downloads the selected CMS files to <out-dir>, resuming cut connections, then gzips them (data.cms.gov may refuse
some networks outside the US; run it from one it accepts). Writes manifest.tsv: subdir, period start, url, raw bytes, rows, sha256 of the raw file.
Usage: python3 box_download.py <catalog.json> <out-dir> [extra]     catalog.json is https://data.cms.gov/data.json; 'extra' fetches the facility-attribute sets"""
import hashlib, json, os, re, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
WANT = {'Payroll Based Journal Daily Nurse Staffing': 'pbj_nurse', 'Skilled Nursing Facility Change of Ownership': 'snf_chow',
        'Skilled Nursing Facility Change of Ownership - Owner Information': 'snf_chow_owner', 'Nursing Home Chain Performance Measures': 'nh_chain',
        'Skilled Nursing Facility All Owners': 'snf_all_owners'}
EXTRA = {'Long-Term Care Facility Characteristics': 'ltc_char', 'Provider of Services File - Quality Improvement and Evaluation System': 'pos_qies',
         'Provider of Services File - Internet Quality Improvement and Evaluation System': 'pos_iqies', 'Skilled Nursing Facility Cost Report': 'snf_cost',
         'Skilled Nursing Facility Enrollments': 'snf_enroll'}
if len(sys.argv) > 3: WANT = EXTRA
out = sys.argv[2]; os.makedirs(out, exist_ok=True); jobs = []
cat = json.load(open(sys.argv[1])); cat = cat['dataset'] if isinstance(cat, dict) else cat
for o in cat:
    sub = WANT.get(re.sub(r'\s*:\s*\d{4}-\d{2}-\d{2}$', '', o['title']))
    if not sub or not o.get('temporal'): continue
    start = o['temporal'][0]['startDate'] if isinstance(o['temporal'], list) else o['temporal'][:10]
    if sub == 'pos_qies' and (start < '2016-10' or start[5:7] != '10'): continue   # one snapshot a year (fourth quarter)
    for x in o.get('distribution', o.get('files', [])):
        url = (x.get('downloadURL') or x.get('accessURL')) if isinstance(x, dict) else x[2]
        if url and url.endswith('.csv'): jobs.append((sub, start, url))
def get(job):
    sub, start, url = job; os.makedirs(f'{out}/{sub}', exist_ok=True); raw = f'{out}/{sub}/{sub}_{start}.csv'
    if os.path.exists(raw + '.gz'): return None
    for attempt in range(6):   # resume first; some CMS paths refuse ranges, so later attempts start again from zero
        if attempt >= 2 and os.path.exists(raw): os.remove(raw)
        rc = subprocess.run(['curl', '-sfL'] + (['-C', '-'] if attempt < 2 else []) + ['-A', 'staffing-forecast-research/0.1', '-o', raw, url]).returncode
        if rc == 0: break
    if rc != 0: return f'FAIL\t{sub}\t{start}\t{url}\trc={rc}'
    h = hashlib.sha256(); rows = 0
    with open(raw, 'rb') as f:
        for chunk in iter(lambda: f.read(1 << 22), b''): h.update(chunk); rows += chunk.count(b'\n')
    size = os.path.getsize(raw); subprocess.run(['gzip', '-6', raw], check=True)
    return f'{sub}\t{start}\t{url}\t{size}\t{rows}\t{h.hexdigest()}'
with ThreadPoolExecutor(3) as ex, open(f'{out}/manifest.tsv', 'a') as m:
    for line in ex.map(get, jobs):
        if line: m.write(line + '\n'); m.flush(); print(line.split('\thttp')[0], line.split('\t')[-3:-1] if not line.startswith('FAIL') else '', flush=True)
print('DONE', flush=True)
