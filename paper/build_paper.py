"""Render paper.md to paper.html and paper.pdf (headless Chrome).  python paper/build_paper.py"""
import base64, os, re, subprocess
import markdown
HERE = os.path.dirname(os.path.abspath(__file__))
src = open(os.path.join(HERE, 'paper.md')).read()
fm, body = re.match(r'---\n(.*?)\n---\n(.*)', src, re.S).groups()
meta = dict(re.findall(r'(\w+): "(.*)"', fm))
html = markdown.markdown(body, extensions=['tables'])
# figures: <p><img alt="Figure n. caption" src=...></p> -> <figure> with caption; embed images so the HTML is self-contained
def fig(m):
    alt, path = m.group(1), m.group(2)
    data = base64.b64encode(open(os.path.join(HERE, path), 'rb').read()).decode()
    cap = re.sub(r'^(Figure \d+\.)', r'<b>\1</b>', alt)
    return f'<figure><img src="data:image/png;base64,{data}" alt="{alt}"><figcaption>{cap}</figcaption></figure>'
html = re.sub(r'<p><img alt="([^"]*)" src="([^"]*)" ?/?></p>', fig, html)
html = re.sub(r'<p><strong>(Table \d+\..*?)</strong></p>\s*(<table>.*?</table>)', r'<div class="tbl"><p class="tcap"><b>\1</b></p>\2</div>', html, flags=re.S)
css = """
@page { size: Letter; margin: 0.9in 0.85in; }
body { font-family: 'Source Serif 4', Georgia, serif; font-size: 10.5pt; line-height: 1.45; color: #111; max-width: 7in; margin: 0 auto; }
h1 { font-size: 17pt; line-height: 1.25; text-align: center; margin: 0 0 10px; font-weight: 700; }
.author { text-align: center; font-size: 11pt; margin: 0; } .affil { text-align: center; font-size: 9.5pt; color: #333; margin: 2px 0 0; } .date { text-align: center; font-size: 9.5pt; color: #555; margin: 2px 0 18px; }
h2 { font-size: 12.5pt; margin: 20px 0 6px; } h3 { font-size: 11pt; margin: 14px 0 4px; }
p { margin: 0 0 8px; text-align: justify; hyphens: manual; }
h2#abstract + p, .abstract { font-size: 10pt; }
table { border-collapse: collapse; width: 100%; font-size: 8.1pt; margin: 6px 0 12px; break-inside: avoid; }
th, td { border-bottom: 1px solid #ccc; padding: 3px 5px; text-align: left; vertical-align: top; }
th { border-bottom: 1.5px solid #222; border-top: 1.5px solid #222; }
.tbl { break-inside: avoid; } td:not(:first-child) { white-space: nowrap; }
.tcap { font-size: 9pt; margin: 10px 0 2px; text-align: left; }
figure { margin: 10px 0 14px; break-inside: avoid; text-align: center; } figure img { width: 100%; }
figcaption { font-size: 8.8pt; text-align: left; color: #222; margin-top: 4px; }
ol, ul { margin: 0 0 8px 0; padding-left: 20px; } li { margin-bottom: 3px; }
code { font-size: 8.8pt; }
.refs p { font-size: 8.8pt; text-align: left; margin-bottom: 4px; padding-left: 22px; text-indent: -22px; }
"""
html = html.replace('<h2>References</h2>', '<h2>References</h2><div class="refs">') + '</div>'
html = html.replace('<h2>Abstract</h2>', '<h2 id="abstract">Abstract</h2>')
page = f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><title>{meta['title']}</title>
<meta name="viewport" content="width=device-width, initial-scale=1"><meta name="claude:search" content="A research paper laid out as a typeset preprint: an open benchmark for forecasting US nursing-home residents and nurse staffing from public Medicare payroll data, compared with pretrained forecasting models. Readers scroll through the abstract, tables, figures, an ownership-change analysis and references. Also called a preprint, white paper or academic article.">
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Source+Serif+4:ital,opsz,wght@0,8..60,400;0,8..60,700;1,8..60,400&display=swap">
<style>{css}</style></head><body><h1>{meta['title']}</h1><p class="author">{meta['author']}</p><p class="affil">{meta.get('affiliation', '')}</p><p class="date">{meta['date']}</p>{html}</body></html>"""
open(os.path.join(HERE, 'paper.html'), 'w').write(page)
chrome = '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'
subprocess.run([chrome, '--headless=new', '--disable-gpu', '--no-pdf-header-footer', '--virtual-time-budget=10000',
                f'--print-to-pdf={os.path.join(HERE, "paper.pdf")}', 'file://' + os.path.join(HERE, 'paper.html')], capture_output=True)
print('paper.html, paper.pdf written')
