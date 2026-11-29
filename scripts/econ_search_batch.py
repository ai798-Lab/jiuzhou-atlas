"""批量并行跑 byted-web-search，结果原样存盘（当数据处理）。
用法: python -I econ_search_batch.py <queries.tsv> <out_dir>
queries.tsv 每行: key<TAB>query
"""
import sys, os, subprocess, time
from concurrent.futures import ThreadPoolExecutor
SEARCH = os.path.expanduser('~/.claude/skills/byted-web-search/scripts/web_search.py')
qf, out = sys.argv[1], sys.argv[2]
os.makedirs(out, exist_ok=True)
items = [l.rstrip('\n').split('\t', 1) for l in open(qf, encoding='utf-8') if '\t' in l]
def run(kq):
    k, q = kq
    fp = os.path.join(out, k + '.txt')
    if os.path.exists(fp) and os.path.getsize(fp) > 200:
        return k
    for i in range(4):
        r = subprocess.run([sys.executable, '-I', SEARCH, q, '--count', '8'], capture_output=True, text=True, timeout=120)
        if 'Error' not in r.stderr:
            break
        time.sleep(3 + 3 * i)
    open(fp, 'w', encoding='utf-8').write('QUERY: ' + q + '\n' + r.stdout + ('\n[stderr]\n' + r.stderr if r.stderr else ''))
    return k
with ThreadPoolExecutor(6) as ex:
    for k in ex.map(run, items):
        print('done', k, flush=True)
