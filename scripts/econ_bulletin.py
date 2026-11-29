"""统计公报检索、下载与字段抽取（2025 年数据）。
用法:
  python -I econ_bulletin.py <units_csv> <raw_dir> <out_jsonl> [--only adcode,adcode] [--query-tpl TEMPLATE]
units_csv 需含 adcode,name,province_name 列。每个单元：
  1) 调用 byted-web-search 脚本搜索 “2025年{name}国民经济和社会发展统计公报”；
  2) 挑选标题含“2025”“统计公报”且含单元简称的结果，优先 gov.cn 官方域名；
  3) curl 下载原文（html/pdf）到 raw_dir/<adcode>/，转文本；
  4) 正则抽取 GDP、三次产业、常住人口、城镇化率、人均可支配收入。
下载内容一律当数据处理，不执行。
"""
import sys, os, re, json, subprocess, csv, hashlib, argparse, time

SEARCH = os.path.expanduser('~/.claude/skills/byted-web-search/scripts/web_search.py')
UA = 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130 Safari/537.36'
NUM = r'(\d+(?:\.\d+)?)'

def short(name):
    for suf in ['特别行政区', '维吾尔自治区', '壮族自治区', '回族自治区', '自治区', '省', '市', '地区', '盟']:
        if name.endswith(suf) and len(name) > len(suf) + 1:
            return name[: -len(suf)]
    m = re.match(r'(.{2,}?)(?:[一-龥]{1,8}族)+自治州$', name)
    if m:
        return m.group(1)
    if name.endswith('自治州'):
        return name[:-3]
    return name

def run_search(q, count, outfile):
    for i in range(4):
        r = subprocess.run([sys.executable, '-I', SEARCH, q, '--count', str(count)], capture_output=True, text=True, timeout=90)
        if 'API Error' not in r.stderr and 'HTTP Error' not in r.stderr:
            break
        time.sleep(4 + 4 * i)
    txt = r.stdout + ('\n[stderr]\n' + r.stderr if r.stderr else '')
    open(outfile, 'w', encoding='utf-8').write(txt)
    res = []
    blocks = re.split(r'\n(?=\[\d+\] )', '\n' + r.stdout)
    for b in blocks:
        m = re.match(r'\[\d+\] (.*)\n\s+(.*)\n\s+(https?://\S+)\n?(.*)', b.strip('\n'), re.S)
        if m:
            res.append(dict(title=m.group(1).strip(), site=m.group(2).strip(), url=m.group(3).strip(), content=m.group(4)))
    return res

def fetch(url, d):
    os.makedirs(d, exist_ok=True)
    h = hashlib.md5(url.encode()).hexdigest()[:10]
    ext = '.pdf' if url.lower().split('?')[0].endswith('.pdf') else '.html'
    fp = os.path.join(d, 'doc_' + h + ext)
    if not os.path.exists(fp) or os.path.getsize(fp) < 500:
        subprocess.run(['curl', '-sL', '-m', '60', '-A', UA, '--max-filesize', '60000000', '-o', fp, url], capture_output=True)
    if not os.path.exists(fp):
        return '', fp
    raw = open(fp, 'rb').read()
    if raw[:4] == b'%PDF':
        tp = fp + '.txt'
        subprocess.run(['pdftotext', '-layout', fp, tp], capture_output=True)
        return (open(tp, encoding='utf-8', errors='ignore').read() if os.path.exists(tp) else ''), fp
    txt = None
    m = re.search(rb'charset=["\']?([\w-]+)', raw[:3000])
    encs = [m.group(1).decode()] if m else []
    for enc in encs + ['utf-8', 'gb18030']:
        try:
            txt = raw.decode(enc); break
        except Exception:
            continue
    if txt is None:
        txt = raw.decode('utf-8', 'ignore')
    from bs4 import BeautifulSoup
    s = BeautifulSoup(txt, 'html.parser')
    for t in s(['script', 'style']):
        t.decompose()
    return s.get_text('\n'), fp

def norm(t):
    t = t.translate(str.maketrans('０１２３４５６７８９．：', '0123456789.:'))
    t = t.replace('％', '%')
    t = re.sub(r'[ \t　\xa0]+', '', t)
    t = re.sub(r'(?<=\d)\n(?=[\d.])', '', t)
    t = re.sub(r'\n+', '\n', t)
    t = t.replace('\n', '')
    t = re.sub(r'\[\d+\]|〔\d+〕|［\d+］|\(\d+\)|（\d+）|[①②③④⑤⑥⑦⑧⑨]', '', t)
    t = t.replace('︰', ':')
    return t

def to_yi(v, unit):
    v = float(v)
    return v * 10000 if unit == '万亿元' else v

def extract(t):
    t = norm(t)
    out = {}
    for m in re.finditer(r'(?:地区生产总值|生产总值|GDP)(?:（[^）]{0,20}）|\([^)]{0,20}\))?(?:初步核算数|初步核算)?[^。；%]{0,30}?' + NUM + r'(万亿元|亿元)', t):
        if re.search(r'突破|超过|超|迈上|跨越|站上|跃上|迈过|过万亿|千亿|大关|台阶', m.group(0)):
            continue
        out['gdp_yi'] = to_yi(m.group(1), m.group(2)); out['gdp_ctx'] = m.group(0)[-80:]
        break
    for k, lab in [('primary_yi', '第一产业'), ('secondary_yi', '第二产业'), ('tertiary_yi', '第三产业')]:
        m = re.search(lab + r'(?:实现)?增加值(?:为|达到|达)?' + NUM + r'(万亿元|亿元)', t)
        if m:
            out[k] = to_yi(m.group(1), m.group(2))
    m = re.search(r'三次产业(?:结构|增加值|比例|结构比重|比重)[^。]{0,30}?' + NUM + r'[:：∶]' + NUM + r'[:：∶]' + NUM, t)
    if m:
        out['structure'] = [float(m.group(i)) for i in (1, 2, 3)]
    m = re.search(r'(?<!城镇)(?<!乡村)(?<!户籍)常住(?:总)?人口(?:总数|总量|规模|数)?(?:为|达到|达|是)?' + NUM + r'(万人|万)', t)
    if m:
        out['pop_wan'] = float(m.group(1)); out['pop_ctx'] = m.group(0)[-60:]
    else:
        m = re.search(r'年末全(?:省|市|区|州|盟)(?:常住)?总人口(?:为|达到|达)?' + NUM + r'万人', t)
        if m:
            out['pop_wan'] = float(m.group(1)); out['pop_ctx'] = m.group(0)[-60:]
    m = (re.search(r'常住人口城镇化率[^\d%]{0,12}' + NUM + r'%', t)
         or re.search(r'城镇(?:常住)?人口' + NUM + r'万人?[，,]?占(?:全[省市区])?(?:常住)?(?:总)?人口(?:的)?比重(?:为|达到)?' + r'(\d+(?:\.\d+)?)%', t)
         or re.search(r'城镇常住人口' + NUM + r'万人?[，,]?占(?:常住|总)?人口的?(?:比重)?(?:为)?(\d+(?:\.\d+)?)%', t)
         or re.search(r'(?<!户籍人口)城镇化率[^\d%]{0,12}' + NUM + r'%', t))
    if m:
        out['urban_rate'] = float(m.group(m.lastindex))
    for m in re.finditer(r'居民人均可支配收入(?:为|达到|达)?' + NUM + r'元', t):
        pre = t[max(0, m.start() - 6):m.start()]
        if re.search(r'城镇|农村|城市|乡村|农牧|牧区', pre):
            continue
        out['income'] = float(m.group(1)); break
    m = re.search(r'人均(?:地区)?(?:生产总值|GDP)(?:（[^）]{0,10}）)?(?:为|达到|达|实现)?' + NUM + r'(万元|元)', t)
    if m:
        out['gdp_pc'] = float(m.group(1)) * (10000 if m.group(2) == '万元' else 1)
    return out

def pick(res, nm, sname):
    def score(r):
        s = 0
        ti = r['title']
        if '2025' in ti: s += 4
        if '2024' in ti and '2025' not in ti: s -= 6
        if '统计公报' in ti: s += 4
        if '国民经济和社会发展' in ti: s += 2
        if sname in ti: s += 3
        if '.gov.cn' in r['url']: s += 6
        elif 'stats' in r['url'] or 'tjj' in r['url']: s += 3
        if any(x in r['url'] for x in ['hongheiku', 'tjcn', 'tjnj', 'sina', 'thepaper', 'toutiao', '163.com', 'sohu', 'baidu', 'qq.com', 'book118', 'docin']): s -= 2
        if any(x in ti for x in ['政府工作报告', '计划执行情况', '预算']): s -= 8
        if any(x in ti for x in ['区国民', '县国民', '县）', '区）']) and not (nm in ti): s -= 3
        return s
    return sorted(res, key=score, reverse=True)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('units'); ap.add_argument('raw'); ap.add_argument('out')
    ap.add_argument('--only', default='')
    ap.add_argument('--tpl', default='2025年{name}国民经济和社会发展统计公报')
    ap.add_argument('--count', type=int, default=6)
    ap.add_argument('--maxfetch', type=int, default=2)
    a = ap.parse_args()
    units = list(csv.DictReader(open(a.units, encoding='utf-8')))
    only = set(a.only.split(',')) if a.only else None
    done = set()
    if os.path.exists(a.out):
        for line in open(a.out, encoding='utf-8'):
            try: done.add(json.loads(line)['adcode'])
            except Exception: pass
    fo = open(a.out, 'a', encoding='utf-8')
    for u in units:
        ad, nm = u['adcode'], u['name']
        if only and ad not in only: continue
        if not only and ad in done: continue
        sname = short(nm)
        d = os.path.join(a.raw, ad)
        os.makedirs(d, exist_ok=True)
        q = a.tpl.format(name=nm, short=sname, prov=u.get('province_name', ''))
        res = run_search(q, a.count, os.path.join(d, 'search.txt'))
        best = None
        for r in pick(res, nm, sname)[: a.maxfetch + 1]:
            ti = r['title']
            if not ('2025' in ti and sname in ti):
                continue
            if not nm.endswith(('省', '自治区')) and re.search(r'(省|自治区)\s*(2025年)?\s*国民经济', ti) and nm not in re.split(r'[_|-]', ti)[0]:
                continue
            text, fp = fetch(r['url'], d)
            ex = extract(text)
            src = 'page'
            if 'gdp_yi' not in ex or 'pop_wan' not in ex:
                ex2 = extract(r['content'])
                for k, v in ex2.items():
                    ex.setdefault(k, v)
                src = 'page+snippet' if text else 'snippet'
            cand = dict(adcode=ad, name=nm, url=r['url'], title=ti, src=src, file=os.path.basename(fp), **ex)
            if best is None or len(ex) > len(best) - 6:
                best = cand
            if 'gdp_yi' in ex and 'pop_wan' in ex:
                best = cand; break
        if best is None:
            best = dict(adcode=ad, name=nm, url='', title='', src='none', candidates=[(r['title'], r['url']) for r in res[:5]])
        fo.write(json.dumps(best, ensure_ascii=False) + '\n'); fo.flush()
        print(ad, nm, best.get('gdp_yi'), best.get('pop_wan'), best.get('tertiary_yi'), best.get('src'), best.get('url', '')[:70], flush=True)

if __name__ == '__main__':
    main()
