"""解析民政部县以上行政区划代码 HTML -> 省级与地级单元清单。
用法: python -I econ_parse_mca.py <mca_html> <out_csv>
"""
import sys, re, csv
from bs4 import BeautifulSoup

src, out = sys.argv[1], sys.argv[2]
html = open(src, 'rb').read().decode('utf-8', 'ignore')
soup = BeautifulSoup(html, 'html.parser')
rows = []
for tr in soup.find_all('tr'):
    cells = [td.get_text(strip=True) for td in tr.find_all('td')]
    cells = [c for c in cells if c]
    for i, c in enumerate(cells):
        if re.fullmatch(r'\d{6}', c) and i + 1 < len(cells):
            rows.append((c, cells[i + 1].replace('　', '').strip()))
            break
codes = dict(rows)
prov = {c: n for c, n in rows if c.endswith('0000')}
MUNI = {'110000', '120000', '310000', '500000'}
out_rows = []
for c, n in rows:
    p = c[:2] + '0000'
    if c.endswith('0000'):
        level = 'province'
    elif c.endswith('00'):
        level = 'prefecture'
    else:
        continue
    out_rows.append(dict(adcode=c, name=n, level=level, province_adcode=p, province_name=prov.get(p, '')))
# 直辖市本身作为地级单元
for m in MUNI:
    out_rows.append(dict(adcode=m, name=prov[m], level='prefecture_muni', province_adcode=m, province_name=prov[m]))
# 省直辖县级行政单位（如 429000/419000/469000/659000 不是地级单元，跳过但记录）
with open(out, 'w', newline='', encoding='utf-8') as f:
    w = csv.DictWriter(f, fieldnames=list(out_rows[0].keys()))
    w.writeheader(); w.writerows(out_rows)
from collections import Counter
print(len(rows), Counter(r['level'] for r in out_rows))
print([r for r in out_rows if r['level']=='prefecture' and ('直辖' in r['name'] or r['name'] in ('市辖区','县'))][:20])
