"""在已下载原文中按正则查上下文（原文当数据）。
用法: python -I econ_grep_docs.py <regex> <file> [<file> ...]
"""
import sys, os, re
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from econ_bulletin import norm
from econ_reextract import text
pat = re.compile(sys.argv[1])
for fp in sys.argv[2:]:
    try:
        t = norm(text(fp))
    except Exception as e:
        print(fp, 'ERR', e); continue
    hits = [t[max(0, m.start()-60):m.end()+40] for m in pat.finditer(t)][:6]
    print('##', os.path.basename(os.path.dirname(fp)), os.path.basename(fp), len(t), t[:80].replace('\n',' '))
    for h in hits: print('   ', h)
