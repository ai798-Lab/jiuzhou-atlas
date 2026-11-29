"""下载单个 URL 到指定目录并抽取统计字段（复用 econ_bulletin 的函数）。
用法: python -I econ_fetch_extract.py <out_dir> <url> [<url> ...]
"""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from econ_bulletin import fetch, extract, norm
d = sys.argv[1]
for u in sys.argv[2:]:
    t, fp = fetch(u, d)
    ex = extract(t)
    print(json.dumps(dict(url=u, file=os.path.basename(fp), chars=len(t), **ex), ensure_ascii=False))
