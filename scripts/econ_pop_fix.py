"""补抓地级市 2025 年末常住人口（公报未写或抽取失败时）。
用法: python -I econ_pop_fix.py <units_csv> <raw_dir> <out_jsonl> <adcode,adcode,...>
搜索“{市名}2025年末常住人口”，在搜索摘要与原文中找“{市名/全市}…常住人口…万人”，优先 gov.cn 来源。
"""
import sys, os, re, json, csv
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from econ_bulletin import run_search, fetch, norm, short, NUM

units, raw, outp, only = sys.argv[1], sys.argv[2], sys.argv[3], set(sys.argv[4].split(','))
TPL = sys.argv[5] if len(sys.argv) > 5 else '{name}2025年末常住人口'
TAG = sys.argv[6] if len(sys.argv) > 6 else 'pop'
fo = open(outp, 'a', encoding='utf-8')
for u in csv.DictReader(open(units, encoding='utf-8')):
    ad, nm = u['adcode'], u['name']
    if ad not in only: continue
    sn = short(nm)
    d = os.path.join(raw, ad); os.makedirs(d, exist_ok=True)
    res = run_search(TPL.format(name=nm), 8, os.path.join(d, f'search_{TAG}.txt'))
    res.sort(key=lambda r: ('.gov.cn' in r['url']) * 2 + ('2025' in r['title']), reverse=True)
    best = None
    pat = re.compile(r'(?:' + re.escape(sn) + r'|全市|全州|全盟|全地区|全区)[^。；]{0,25}?(?<!城镇)(?<!乡村)(?<!户籍)常住(?:总)?人口(?:总数|总量|为|达到|达|是)?' + NUM + r'万人')
    for r in res:
        txt = norm(r['title'] + r['content'])
        if '2025' not in txt: continue
        for m in pat.finditer(txt):
            ctx = txt[max(0, m.start() - 40):m.end()]
            if '2025' not in ctx and '年末' not in ctx: continue
            if re.search(r'2024年末|2023年末|上年末[^，]{0,4}常住', ctx[:m.start() - max(0, m.start() - 40)] if False else ''):
                continue
            v = float(m.group(1))
            best = dict(adcode=ad, name=nm, pop_wan=v, pop_ctx=ctx[-90:], pop_url=r['url'], pop_title=r['title'])
            break
        if best: break
    if best is None:
        best = dict(adcode=ad, name=nm, pop_wan=None)
    fo.write(json.dumps(best, ensure_ascii=False) + '\n'); fo.flush()
    print(ad, nm, best.get('pop_wan'), best.get('pop_url', '')[:70], flush=True)
