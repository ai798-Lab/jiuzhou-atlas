"""按省搜索“2025年末各市常住人口”类汇总表，在搜索摘要中为指定城市找“城市名…数字(万人)”候选，供人工核对。
用法: python -I econ_prov_table_search.py <raw_dir> <tag> <query> <city1,city2,...>
"""
import sys, os, re
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from econ_bulletin import run_search, norm, short
raw, tag, q, cities = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4].split(',')
d = os.path.join(raw, tag); os.makedirs(d, exist_ok=True)
res = run_search(q, 10, os.path.join(d, 'search.txt'))
for i, r in enumerate(res):
    t = norm(r['content'])
    hits = []
    for c in cities:
        s = short(c)
        for m in re.finditer(re.escape(s) + r'[^0-9。；]{0,12}?(\d{1,4}(?:\.\d{1,2})?)', t):
            hits.append(f"{s}:{m.group(1)}")
            break
    if hits:
        print(f"[{i+1}] {r['title'][:50]} | {r['url'][:110]}\n     " + ' '.join(hits))
