"""Figures for the paper, from saved results only (no model is run).  python src/paper_figures.py -> paper/figures/*.png"""
import json, os, re
import matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); R = lambda f: os.path.join(ROOT, os.environ.get('RESULTS', 'results'), f)   # RESULTS=results_clean for the clean replication
OUT = os.path.join(ROOT, 'paper/figures'); os.makedirs(OUT, exist_ok=True)
NAVY, GREY, PALE, AMBER, INK, RULE = '#14213D', '#8A94A6', '#C9CED6', '#E8A33D', '#2D3748', '#E2DED4'
plt.rcParams.update({'font.family': 'DejaVu Sans', 'font.size': 9, 'axes.edgecolor': '#999999', 'axes.linewidth': 0.6,
                     'axes.spines.top': False, 'axes.spines.right': False, 'axes.grid': True, 'grid.color': RULE,
                     'grid.linewidth': 0.6, 'axes.axisbelow': True, 'xtick.color': INK, 'ytick.color': INK, 'axes.labelcolor': INK,
                     'legend.frameon': False, 'savefig.dpi': 300, 'savefig.bbox': 'tight'})
TITLE = {'census': 'Average daily residents', 'hprd': 'Nurse hours per resident day', 'ctr_share': 'Contract share of hours'}

# Figure 1: contract share of nurse hours by year, and facilities reporting
pc = json.load(open(R('panel_counts.json'))); cs = pc['contract_share_of_hours_by_year']
fig, ax = plt.subplots(1, 2, figsize=(7.2, 2.4))
ax[0].plot([int(y) for y in cs], [v * 100 for v in cs.values()], color=NAVY, marker='o', ms=3.5, lw=1.6)
ax[0].set_title('Contract staff share of nurse hours (%)', loc='left', fontsize=9); ax[0].set_ylim(0, 12)
q = pc['facilities_by_quarter']; ax[1].plot(range(len(q)), list(q.values()), color=NAVY, lw=1.4)
ax[1].set_xticks([k for k, l in enumerate(q) if l.endswith('Q1')][::2]); ax[1].set_xticklabels([l[:4] for l in q if l.endswith('Q1')][::2])
ax[1].set_title('Facilities reporting per quarter', loc='left', fontsize=9); ax[1].set_ylim(11000, 16000)
ax[1].annotate('2020Q1: reporting waived', xy=(12, 12134), xytext=(15, 12300), fontsize=7.5, color=INK, arrowprops=dict(arrowstyle='-', color=GREY, lw=0.6))
fig.savefig(os.path.join(OUT, 'fig1_data.png')); plt.close(fig)

# Figure 2: loss ratio to the Chronos-3 reference by horizon (primary metric, 95% interval), every facility, test
BH = json.load(open(R('test_by_horizon.json')))
fig, ax = plt.subplots(1, 3, figsize=(7.2, 2.3), sharey=True)
for a, target in zip(ax, ('census', 'hprd', 'ctr_share')):
    for name, lab, c, mk, dx in (('final-all', 'Stacked model', NAVY, 'o', -0.06), ('trees-all', 'Trees, no Chronos-3', GREY, 's', 0.06)):
        r = np.array(BH[f'{target}/{name}']); x = np.arange(1, 5) + dx
        a.plot(x, r[:, 0], color=c, marker=mk, ms=4, lw=1.4, label=lab); a.vlines(x, r[:, 1], r[:, 2], color=c, lw=1.1)
    a.axhline(1, color=INK, lw=0.8, ls='--'); a.set_xticks([1, 2, 3, 4]); a.set_xlabel('Quarters ahead'); a.set_title(TITLE[target], loc='left', fontsize=9)
    a.set_ylim(0.84, 1.04)
ax[0].set_ylabel('Loss ratio to Chronos-3'); ax[0].text(2.3, 1.004, 'Chronos-3 = 1', fontsize=7, color=INK)
ax[0].legend(loc='lower left', fontsize=7.5); fig.savefig(os.path.join(OUT, 'fig2_horizon.png')); plt.close(fig)

# Figure 3: one quarter ahead, quarter by quarter (validation sample and test, every facility)
V = json.load(open(R('val_by_quarter.json'))); T = json.load(open(R('test_by_quarter.json')))
fig, ax = plt.subplots(1, 3, figsize=(7.2, 2.4), sharey=True)
for a, target in zip(ax, ('census', 'hprd', 'ctr_share')):
    rows = [(r, 'val') for r in V[target] if r['h'] == 1] + [(r, 'test') for r in T[target] if r['h'] == 1]
    for k, (r, sp) in enumerate(rows):
        v, lo, hi = [(1 - x) * 100 for x in r['ratio']]; c = GREY if sp == 'val' else NAVY; first = r['quarter'].endswith('Q1')
        a.plot([k, k], [lo, hi], color=c, lw=1.2); a.plot(k, v, 'o', ms=5 if first else 3.8, mfc='white' if first else c, mec=c, mew=1.4)
    a.axhline(0, color=INK, lw=0.8, ls='--'); a.set_xticks(range(len(rows))); a.set_xticklabels([r['quarter'][2:] for r, _ in rows], rotation=90, fontsize=7)
    a.set_title(TITLE[target], loc='left', fontsize=9)
ax[0].set_ylabel('% less error than Chronos-3')
fig.savefig(os.path.join(OUT, 'fig3_by_quarter.png')); plt.close(fig)

# Figure 4: ownership change, effect against the same-state comparison, by quarter relative to the change
O = json.load(open(R('ownership_chronos-3-tiny-all_pretest+test.json')))['results']
fig, ax = plt.subplots(1, 3, figsize=(7.2, 2.3), sharey=False)
for a, (key, lab) in zip(ax, (('census', 'Residents'), ('hours', 'Total nurse hours'), ('hprd', 'Nurse hours per resident day'))):
    d = O[key]; pts = [d[f'all_placebo_h{h}'] for h in (1, 2, 3, 4)] + [d[f'all_post_h{h}'] for h in (1, 2, 3, 4)]
    et = [p['event_time'] for p in pts]; v = [p['pct'] * 100 for p in pts]; lo = [p['pct_lo'] * 100 for p in pts]; hi = [p['pct_hi'] * 100 for p in pts]
    c = [GREY] * 4 + [NAVY] * 4
    for x, y, l, h_, cc in zip(et, v, lo, hi, c): a.plot([x, x], [l, h_], color=cc, lw=1.3); a.plot(x, y, 'o', color=cc, ms=4)
    a.axhline(0, color=INK, lw=0.8, ls='--'); a.axvline(-0.5, color=AMBER, lw=1.2); a.set_title(lab, loc='left', fontsize=9)
    a.set_xticks(range(-4, 4)); a.set_xlabel('Quarters from the change')
ax[0].set_ylabel('% against expectation'); ax[0].text(-0.4, ax[0].get_ylim()[1] * 0.9, 'change', color=AMBER, fontsize=7.5)
fig.savefig(os.path.join(OUT, 'fig4_ownership.png')); plt.close(fig)
print(sorted(os.listdir(OUT)))
