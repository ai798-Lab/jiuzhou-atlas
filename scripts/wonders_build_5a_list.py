"""合并文旅部 5A 名单（数据服务栏目 359 条 + 2026-11-05 公示 17 条），匹配省/市/县 adcode。
用法: python -I wonders_build_5a_list.py <sjfw_raw_csv> <notice_html> <datav_all_json> <manual_city_csv> <out_csv>
manual_city_csv: name_raw,city_adcode  人工补的城市归属（找不到前缀时）"""
import sys, re, csv, json
from bs4 import BeautifulSoup
sj, notice, datav, manual, out = sys.argv[1:6]
areas = json.load(open(datav, encoding='utf-8'))
by = {a['adcode']: a for a in areas}
provs = [a for a in areas if a['level'] == 'province']
SHORT = {'北京':'北京市','天津':'天津市','上海':'上海市','重庆':'重庆市','内蒙古':'内蒙古自治区','广西':'广西壮族自治区',
         '西藏':'西藏自治区','宁夏':'宁夏回族自治区','新疆':'新疆维吾尔自治区'}
def prov_full(short):
    if short == '兵团': return '新疆维吾尔自治区'
    if short in SHORT: return SHORT[short]
    for p in provs:
        if p['name'].startswith(short): return p['name']
    raise KeyError(short)
pname2code = {p['name']: p['adcode'] for p in provs}
def aliases(name):
    al = {name}
    for suf in ['特别行政区','自治州','自治县','地区','盟','市','县','区','州','旗']:
        if name.endswith(suf) and len(name) > len(suf) + 1:
            al.add(name[:-len(suf)])
    m = re.match(r'^(.{2,4}?)(?:[^\s]{1,8}族)+自治(州|县|旗)$', name)
    if m: al.update({m.group(1), m.group(1) + m.group(2)})
    return {a for a in al if len(a) >= 2}
def children(code):
    return [a for a in areas if a['parent'] == code]
def match_admin(pcode, text):
    """返回 (city_code, district_code)：最长前缀匹配，先市后县；直辖市 city=省。"""
    muni = pcode in (110000, 120000, 310000, 500000)
    cities = [] if muni else children(pcode)
    dists = children(pcode) if muni else [d for c in cities for d in children(c['adcode'])]
    best = (None, None, 0)
    for c in cities:
        for al in aliases(c['name']):
            if text.startswith(al) and len(al) > best[2]: best = (c['adcode'], None, len(al))
    city = best[0] if not muni else pcode
    rest = text[best[2]:] if best[0] else text
    bd = (None, 0)
    for d in dists:
        if city and not muni and d['parent'] != city: continue
        for al in aliases(d['name']):
            if rest.startswith(al) and len(al) > bd[1]: bd = (d['adcode'], len(al))
    if bd[0] and not city: city = by[bd[0]]['parent']
    if not city:  # 名称中间出现的市名
        for c in cities:
            for al in aliases(c['name']):
                if len(al) >= 2 and al in text and len(al) > best[2]: best = (c['adcode'], None, len(al)); city = c['adcode']
    return city, bd[0]
man = {}
with open(manual, encoding='utf-8') as f:
    for r in csv.DictReader(f): man[r['name_raw']] = int(r['city_adcode'])
rows = []
for r in csv.DictReader(open(sj, encoding='utf-8')):
    prov = prov_full(r['prov_short']); pcode = pname2code[prov]
    name = r['name_raw']
    for pfx in (prov, r['prov_short'] + '省'):
        if name.startswith(pfx) and r['prov_short'] not in ('北京','天津','上海','重庆'): name = name[len(pfx):]; break
    yrs = r['year_raw'].split('/')
    rows.append(dict(name=r['name_raw'], name_core=name, province=prov, province_adcode=pcode, year_rated=yrs[0],
                     year_note=('重评/复牌年份 ' + '/'.join(yrs[1:])) if len(yrs) > 1 else '',
                     status='rated', bingtuan=1 if r['prov_short']=='兵团' else 0,
                     list_source='sjfw.mct.gov.cn 国家5A级旅游景区（数据截止2025-03-11）'))
s = BeautifulSoup(open(notice, encoding='utf-8').read(), 'html.parser').get_text('\n', strip=True)
seg = s[s.find('名单如下'):s.find('公示期为')].split('\n')[1:]
for line in [x for x in seg if x.strip()]:
    p = next(p['name'] for p in provs if line.startswith(p['name']))
    rows.append(dict(name=line[len(p):], name_core=line[len(p):], province=p, province_adcode=pname2code[p], year_rated='2026',
                     year_note='2026-11-05 公示（公示期至11-11），截至2026-11-28未检索到正式确定公告', status='publicized_2026',
                     bingtuan=0, list_source='zwgk.mct.gov.cn t20261105_967575 公示'))
unmatched = []
for r in rows:
    c, d = match_admin(r['province_adcode'], r['name_core'])
    if r['name'] in man: c = man[r['name']]; d = d if d and by[d]['parent'] == c else None
    r['city_adcode'] = c or ''; r['city'] = by[c]['name'] if c else ''
    r['district_adcode'] = d or ''; r['district'] = by[d]['name'] if d else ''
    if not c: unmatched.append((r['province'], r['name']))
cols = ['name','name_core','province','province_adcode','city','city_adcode','district','district_adcode','year_rated','year_note','status','bingtuan','list_source']
with open(out, 'w', newline='', encoding='utf-8') as f:
    w = csv.DictWriter(f, fieldnames=cols); w.writeheader(); w.writerows(rows)
print('rows', len(rows), 'unmatched', len(unmatched))
for u in unmatched: print('UNMATCHED', *u)
