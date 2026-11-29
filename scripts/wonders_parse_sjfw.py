"""解析文旅部数据服务栏目 5A 名单 SSR 页面 -> 中间 CSV。
用法: python -I wonders_parse_sjfw.py <sjfw_html> <out_csv>"""
import sys, re, csv
from bs4 import BeautifulSoup
html = open(sys.argv[1], encoding='utf-8').read()
s = BeautifulSoup(html, 'html.parser')
m = re.search(r'数据截止日期[:：]\s*([0-9年月日]+)', s.get_text())
print('cutoff', m.group(1) if m else None)
counts = {}
for n in s.select('div.n'):
    t = n.get_text(strip=True)
    mm = re.match(r'(.+?)（(\d+)个）', t)
    if mm: counts[mm.group(1)] = int(mm.group(2))
rows = []
for li in s.select('#province div.li'):
    prov = li.select_one('div.tit').get_text(strip=True)
    for a in li.select('div.box a'):
        t = a.get_text(strip=True)
        mm = re.match(r'(.+?)((?:\d{4}/)*\d{4})年$', t)
        rows.append([prov, mm.group(1) if mm else t, mm.group(2) if mm else '', t])
with open(sys.argv[2], 'w', newline='', encoding='utf-8') as f:
    w = csv.writer(f); w.writerow(['prov_short','name_raw','year_raw','text']); w.writerows(rows)
from collections import Counter
c = Counter(r[0] for r in rows)
print('rows', len(rows), 'sum_counts', sum(counts.values()))
for k, v in counts.items():
    if c.get(k) != v: print('MISMATCH', k, v, c.get(k))
print(counts)
