"""Figure for PREDICTION.md: past one-quarter-ahead results by quarter, and the stated expectation for 2026Q3.
Reads results/val_by_quarter.json and results/test_by_quarter.json; writes paper/prediction_2026Q3.html (render to PNG with
headless Chrome: see PREDICTION.md). The expectation numbers below were written on 8 Dec 2026, before 2026Q3 was published."""
import json, os
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
V = json.load(open(f'{ROOT}/results/val_by_quarter.json')); T = json.load(open(f'{ROOT}/results/test_by_quarter.json'))
# Stated expectation for 2026Q3, one quarter ahead: (point, low, high) in "% less error than Chronos-3", and chance of a win
EXPECT = {'census': (7, 1, 10, 80), 'hprd': (6, 2, 9, 90), 'ctr_share': (10, 3, 14, 85)}
TITLE = {'census': 'Residents', 'hprd': 'Nurse time per resident', 'ctr_share': 'Agency share of hours'}
NAVY, SOFT, RULE, AMBER, BURNT, PAPER, GREY = '#14213D', '#4A5568', '#E2DED4', '#E8A33D', '#A3520F', '#F7F5F0', '#8A94A6'
F, G = "Inter, Arial, sans-serif", "Space Grotesk, Verdana, sans-serif"
LO, HI, PH, PW = -4, 16, 400, 470

def t(x, y, s, size=20, w=400, fill=NAVY, fam=F, anchor='start'):
    return f'<text x="{x:.1f}" y="{y:.1f}" font-family="{fam}" font-size="{size}" font-weight="{w}" fill="{fill}" text-anchor="{anchor}">{s}</text>'

def panel(x0, y0, tg):
    Y = lambda v: y0 + PH * (HI - v) / (HI - LO); out = [t(x0, y0 - 52, TITLE[tg], 28, 700, fam=G)]
    past = [(r['quarter'], r['ratio'], 'val') for r in V[tg] if r['h'] == 1] + [(r['quarter'], r['ratio'], 'test') for r in T[tg] if r['h'] == 1]
    n = len(past); slot = (PW - 70) / (n + 2); X = lambda k: x0 + 40 + slot * (k + 0.5)
    for v in range(LO, HI + 1, 4):
        out += [f'<line x1="{x0 + 40}" y1="{Y(v):.1f}" x2="{x0 + PW}" y2="{Y(v):.1f}" stroke="{RULE}" stroke-width="{2 if v == 0 else 1}"/>',
                t(x0 + 30, Y(v) + 6, f'{v}%', 16, 400, SOFT, anchor='end')]
    for k, (q, (r, lo, hi), sp) in enumerate(past):
        c = GREY if sp == 'val' else NAVY; first = q in ('2024Q1', '2025Q1')
        out += [f'<line x1="{X(k):.1f}" y1="{Y((1 - lo) * 100):.1f}" x2="{X(k):.1f}" y2="{Y((1 - hi) * 100):.1f}" stroke="{c}" stroke-width="2"/>',
                f'<circle cx="{X(k):.1f}" cy="{Y((1 - r) * 100):.1f}" r="{8 if first else 6}" fill="{c if not first else PAPER}" stroke="{c}" stroke-width="{3 if first else 0}"/>']
        if q.endswith('Q1'): out.append(t(X(k), y0 + PH + 26, q[:4], 15, 400, SOFT, anchor='middle'))
    p, lo, hi, ch = EXPECT[tg]; xf = X(n + 1)
    out += [f'<rect x="{xf - 16:.1f}" y="{Y(hi):.1f}" width="32" height="{Y(lo) - Y(hi):.1f}" rx="6" fill="{AMBER}" fill-opacity="0.35"/>',
            f'<circle cx="{xf:.1f}" cy="{Y(p):.1f}" r="9" fill="{AMBER}" stroke="{BURNT}" stroke-width="2"/>',
            t(xf, y0 + PH + 26, '2026Q3', 15, 600, BURNT, anchor='middle'),
            f'<line x1="{X(n) + 2:.1f}" y1="{y0}" x2="{X(n) + 2:.1f}" y2="{y0 + PH}" stroke="{RULE}" stroke-width="1" stroke-dasharray="4 5"/>',
            t(x0, y0 + PH + 70, f'We expect about {p}% less error', 22, 700),
            t(x0, y0 + PH + 100, f'(range {lo}% to {hi}%). Chance we win: {ch}%.', 20, 400, SOFT)]
    return out

parts = [t(64, 70, 'RESEARCH RECORD · WRITTEN 8 DECEMBER 2026', 18, 600, BURNT),
         t(64, 122, 'Our prediction for July to September 2026, before the data exists', 40, 700, fam=G),
         t(64, 162, 'How much less forecast error than Amazon’s Chronos-3, one quarter ahead, every US nursing home. Each dot is a past quarter; 0% is a tie.', 20, 400, SOFT)]
for k, tg in enumerate(('census', 'hprd', 'ctr_share')): parts += panel(64 + k * 520, 270, tg)
parts += [f'<circle cx="74" cy="882" r="6" fill="{GREY}"/>', t(88, 888, '2024, 2,000 homes (validation)', 17, 400, SOFT),
          f'<circle cx="374" cy="882" r="6" fill="{NAVY}"/>', t(388, 888, '2025 to mid-2026, every home (test)', 17, 400, SOFT),
          f'<circle cx="724" cy="882" r="8" fill="{PAPER}" stroke="{NAVY}" stroke-width="3"/>', t(740, 888, 'first quarter after the model was trained', 17, 400, SOFT),
          f'<rect x="1150" y="872" width="20" height="20" rx="4" fill="{AMBER}" fill-opacity="0.5"/>', t(1180, 888, 'our expectation for 2026Q3', 17, 400, SOFT),
          t(64, 940, 'A win means less error than Chronos-3 with the 95% interval also clear of a tie. Our 80% ranges should hold the real number 79% to 86% of the time.', 18, 400, NAVY),
          t(64, 970, 'Forecasts frozen 8 Dec 2026 04:38 UTC, fingerprint 18fb9c9a…e80bacc (SHA256SUMS). Scored by src/score_prospective.py, fixed today. We publish the result either way.', 18, 400, SOFT)]
svg = f'<svg xmlns="http://www.w3.org/2000/svg" width="1600" height="1000" viewBox="0 0 1600 1000"><rect width="1600" height="1000" fill="{PAPER}"/>' + ''.join(parts) + '</svg>'
html = ('<!DOCTYPE html><html><head><meta charset="utf-8"><link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Space+Grotesk:wght@400;700&family=Inter:wght@400;600;700&display=swap">'
        '<style>html,body{margin:0;background:#F7F5F0}</style></head><body>' + svg + '</body></html>')
open(f'{ROOT}/paper/prediction_2026Q3.svg', 'w').write(svg); open(f'{ROOT}/paper/prediction_2026Q3.html', 'w').write(html)
