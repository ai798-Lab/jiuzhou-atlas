"""组装 prefectures.csv 与 workforce_by_city.csv（产业结构信号，取自各市 2025 年统计公报原文）。
用法: python -I econ_build_prefectures.py <project_root>
"""
import sys, os, json, csv, re, glob
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from econ_bulletin import norm, NUM
from econ_reextract import text as doc_text  # noqa: E402

ROOT = sys.argv[1]
C = os.path.join(ROOT, 'data/clean/econ')
RAWC = os.path.join(ROOT, 'data/raw/econ/city_bulletins_2025')
MIRRORS = ['hongheiku', 'tjcn', 'tjnj', 'sina', 'thepaper', 'toutiao', '163.com', 'sohu', 'baidu', 'qq.com', 'book118', 'docin', 'gelonghui', 'jiemian', 'yicai']

def load_ex():
    ex = {}
    for fp in sorted(glob.glob(os.path.join(C, '_pref_extract_*.jsonl'))) + sorted(glob.glob(os.path.join(C, '_pref_fix_*.jsonl'))) + sorted(glob.glob(os.path.join(C, '_extra_extract*.jsonl'))):
        for l in open(fp, encoding='utf-8'):
            d = json.loads(l)
            old = ex.get(d['adcode'])
            # 后跑的修补结果在“更完整”时覆盖
            score = lambda x: (x is not None) and (('gdp_yi' in x) + ('pop_wan' in x) + ('.gov.cn' in x.get('url', '')) * 0.5)
            isfix = '_pref_fix_' in fp
            if old is None or score(d) >= score(old) or (isfix and d.get('gdp_yi')):
                ex[d['adcode']] = d
    for fp in sorted(glob.glob(os.path.join(C, '_pop_fix_*.jsonl'))):
        for l in open(fp, encoding='utf-8'):
            d = json.loads(l)
            e = ex.setdefault(d['adcode'], {'adcode': d['adcode']})
            if d.get('pop_wan') and not e.get('pop_wan'):
                e['pop_wan'] = d['pop_wan']
                e['note'] = (e.get('note', '') + f"常住人口取自 {d.get('pop_url','')}（{d.get('pop_title','')[:40]}）").strip()
    return ex

SIG = {
    'rd_intensity_pct': [r'(?:研究与试验发展|R&D)(?:（R&D）|\(R&D\))?(?:经费)?(?:投入|支出)?[^。；]{0,40}?(?:占(?:全[省市区州])?(?:地区生产总值|GDP|生产总值)(?:的)?比(?:重|例)|投入强度)(?:为|达到|达|提高到|提升至)?' + NUM + '%'],
    'hightech_mfg_share_of_industry_pct': [r'高技术制造业增加值[^。；]{0,40}?占(?:全[市州区盟])?规模以上工业(?:增加值)?(?:的)?比重(?:为|达到|达|提高到)?' + NUM + '%'],
    'hightech_enterprises': [r'(?:国家级|国家)?高新技术企业(?:总数|数量|数|总量)?(?:达到|达|突破|超过|增至|为|有)?' + NUM + r'(万)?家'],
    'finance_va_yi': [r'金融业(?:实现)?增加值(?:为|达到|达)?' + NUM + r'亿元'],
    'industry_va_yi': [r'(?:全部|全市|全年)?工业(?:实现)?增加值(?:为|达到|达)?' + NUM + r'亿元'],
    'info_software_va_yi': [r'信息传输、?软件和信息技术服务业(?:实现)?增加值(?:为|达到|达)?' + NUM + r'亿元'],
}

def signals(t):
    t = norm(t)
    out = {}
    for k, pats in SIG.items():
        for p in pats:
            m = re.search(p, t)
            if m:
                v = float(m.group(1))
                if k == 'hightech_enterprises' and m.lastindex and m.lastindex >= 2 and m.group(2) == '万':
                    v *= 10000
                out[k] = v
                out[k + '_ctx'] = m.group(0)[-70:]
                break
    return out

SIG_GDP_BASE = {'654000': 3470.95}  # 伊犁州公报行业增加值为全州口径
BT_NOTE = ('新疆生产建设兵团师市，本表不单列 GDP 与人口（标 overlap_in_host，地图应显示“并入地州/未单列”而不是 0）。'
           '依据：自治区 2025 年公报南疆、北疆、东疆三片 GDP 之和 = 全疆 21462.14 亿元；南疆五地州之和（6438.98）与东疆两市之和（1831.05）都与分片总量严格相等，'
           '说明这两片的兵团经济量已计入所在地州；北疆七个地州市（伊犁取州直口径）之和 12645.92 亿元，比北疆总量 13192.11 少 546.19 亿元，'
           '这部分未落在任何地州行里，推测主要是自治区直辖的兵团城市，但公报未拆分，本表不做分摊。')
BT_EXTRA = {'659004': '五家渠市：昌吉州公报注明其 GDP 已计入昌吉州。',
            '659002': '阿拉尔市：位于阿克苏地区范围，属南疆，南疆分片 GDP 等于五地州之和，未另计。',
            '659003': '图木舒克市：属南疆，南疆分片 GDP 等于五地州之和，未另计。',
            '659009': '昆玉市：属南疆，南疆分片 GDP 等于五地州之和，未另计。',
            '659006': '铁门关市：巴州公报人口注明“不含铁门关市”；南疆分片 GDP 等于五地州之和，铁门关未另计。'}

def main():
    units = list(csv.DictReader(open(os.path.join(C, '_divisions_raw.csv'), encoding='utf-8')))
    prov = {u['adcode']: u for u in units if u['level'] == 'province'}
    pref = [dict(u, unit_type='prefecture') for u in units if u['level'] == 'prefecture']
    # 省直辖县级单元与兵团师市：geo 有独立格子，需要在 econ 中有对应行
    exu = os.path.join(C, '_units_extra.csv')
    if os.path.exists(exu):
        pref += list(csv.DictReader(open(exu, encoding='utf-8')))
    pv = {r['adcode']: r for r in csv.DictReader(open(os.path.join(C, 'provinces.csv'), encoding='utf-8'))}
    ov = {}
    ovp = os.path.join(C, '_pref_overrides.json')
    if os.path.exists(ovp):
        ov = json.load(open(ovp, encoding='utf-8'))
    exo = os.path.join(C, '_extra_overrides.json')
    if os.path.exists(exo):
        ov.update(json.load(open(exo, encoding='utf-8')))
    ex = load_ex()
    rows, wrows = [], []
    for u in pref:
        ad = u['adcode']; d = dict(ex.get(ad, {}))
        o = ov.get(ad, {})
        if 'note_replace' in o:
            d['note'] = o['note_replace']
        for k, v in o.items():
            if k in ('note_replace',) or (k == 'note' and 'note_replace' in o):
                continue
            if k == 'note':
                d['note'] = (d.get('note', '') + '；' + v).strip('；')
            elif v is None:
                d.pop(k, None)
            else:
                d[k] = v
        # 防误抓：地级市 GDP 不应接近全省
        P = pv.get(u['province_adcode'])
        if d.get('gdp_yi') and P and P['gdp_yi'] and d['gdp_yi'] > 0.6 * float(P['gdp_yi']) and ad not in ov:
            d = {'adcode': ad, 'note': '检索结果为省级公报，已剔除'}
        if u['unit_type'] == 'bingtuan_city':
            rows.append(dict(adcode=ad, name=u['name'], province_adcode=u['province_adcode'], unit_type='bingtuan_city', year=2025,
                             estimated=False, estimated_fields='', source_url='https://www.xinjiang.gov.cn/xinjiang/tjgb/202607/2bb53ad182344d03a31714993ecd71af.shtml',
                             source_type='none', data_status='overlap_in_host',
                             note=BT_NOTE + BT_EXTRA.get(ad, '')))
            continue
        url = d.get('url', '')
        stype = 'none'
        if url:
            stype = 'official' if ('.gov.cn' in url and not any(m in url for m in MIRRORS)) else 'mirror'
        if url and any(m in url for m in ['hongheiku', 'xzqh.org', 'chinabidding', 'crei.com.cn', 'chinadaily', 'lhratings']):
            stype = 'mirror' if 'chinadaily' not in url else 'media'
        if (d.get('src') == 'snippet' and d.get('src_override') != 'page') or d.get('src_override') == 'snippet':
            stype += '+search_snippet'
        gdp, pop = d.get('gdp_yi'), d.get('pop_wan')
        r = dict(adcode=ad, name=u['name'], province_adcode=u['province_adcode'], unit_type=u['unit_type'], year=2025,
                 population_wan=pop, gdp_yi=gdp)
        note = []
        if d.get('gdp_pc') and gdp and not pop:
            pass
        elif d.get('gdp_pc') and gdp and pop and 0.7 < d['gdp_pc'] / (gdp * 1e8 / (pop * 1e4)) < 1.4:
            r['gdp_per_capita_yuan'] = round(d['gdp_pc'])
        elif gdp and pop:
            r['gdp_per_capita_yuan'] = round(gdp * 1e8 / (pop * 1e4)); note.append('人均GDP=GDP/年末常住人口')
        te = d.get('tertiary_yi')
        if te is None and gdp and d.get('primary_yi') is not None and d.get('secondary_yi') is not None:
            te = gdp - d['primary_yi'] - d['secondary_yi']; note.append('三产=GDP-一产-二产')
        if te is not None and gdp:
            r['tertiary_share'] = round(te / gdp * 100, 2)
        elif d.get('structure') and len(d['structure']) == 3 and 95 < sum(d['structure']) < 105:
            r['tertiary_share'] = d['structure'][2]; note.append('三产占比取公报三次产业结构比')
        est = []
        if not pop and gdp and d.get('gdp_pc'):
            pop = round(gdp * 1e8 / d['gdp_pc'] / 1e4, 2)
            r['population_wan'] = pop; est.append('population_wan')
            note.append('公报未发布年末常住人口，用 GDP÷公报“按常住人口计算的人均GDP”反推（约等于年平均常住人口）')
            r['gdp_per_capita_yuan'] = round(d['gdp_pc'])
        r['estimated'] = bool(est); r['estimated_fields'] = ','.join(est)
        r['source_url'] = url
        r['source_type'] = stype
        if d.get('note'): note.append(d['note'])
        r['note'] = '；'.join(note)
        r['data_status'] = 'ok' if (gdp and r.get('population_wan')) else ('partial' if (gdp or r.get('population_wan')) else 'missing')
        rows.append(r)
        # 信号
        fp = os.path.join(RAWC, ad, d.get('file') or '_')
        if d.get('file') and os.path.exists(fp):
            s = signals(doc_text(fp))
            if s:
                w = dict(adcode=ad, name=u['name'], province_adcode=u['province_adcode'], year=2025)
                w.update({k: v for k, v in s.items() if not k.endswith('_ctx')})
                gbase = SIG_GDP_BASE.get(ad, gdp)
                if gbase:
                    for k in ('finance_va_yi', 'industry_va_yi', 'info_software_va_yi'):
                        if k in s and s[k] < gbase:
                            w[k.replace('_va_yi', '_share_of_gdp_pct')] = round(s[k] / gbase * 100, 2)
                w['evidence'] = ' | '.join(f"{k}:{v}" for k, v in s.items() if k.endswith('_ctx'))
                if ad in SIG_GDP_BASE:
                    w['evidence'] += f' | 口径说明：公报这些行业指标为伊犁州全州口径（含塔城、阿勒泰），占比按全州 GDP {SIG_GDP_BASE[ad]} 亿元计算'
                w['source_url'] = url
                wrows.append(w)
    # 直辖市与港澳台整体单元
    for ad in ['110000', '120000', '310000', '500000', '810000', '820000', '710000']:
        p = pv[ad]
        rows.append(dict(adcode=ad, name=p['name'], province_adcode=ad,
                         unit_type={'810000': 'sar_whole', '820000': 'sar_whole', '710000': 'taiwan_whole'}.get(ad, 'municipality_whole'),
                         year=2025, population_wan=p['population_wan'], gdp_yi=p['gdp_yi'], gdp_per_capita_yuan=p['gdp_per_capita_yuan'],
                         tertiary_share=p['tertiary_share'], source_url='见 provinces.csv source_note', source_type='official', data_status='ok',
                         note='同省级口径' + ('；人口为户籍口径（其他单元为常住口径）' if ad == '710000' else '')))
    for r in rows:
        r.setdefault('estimated', False); r.setdefault('estimated_fields', '')
    cols = ['adcode', 'name', 'province_adcode', 'unit_type', 'year', 'population_wan', 'gdp_yi', 'gdp_per_capita_yuan', 'tertiary_share', 'estimated', 'estimated_fields', 'source_url', 'source_type', 'data_status', 'note']
    with open(os.path.join(C, 'prefectures.csv'), 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fieldnames=cols, extrasaction='ignore'); w.writeheader(); w.writerows(rows)
    wc = ['adcode', 'name', 'province_adcode', 'year', 'rd_intensity_pct', 'hightech_mfg_share_of_industry_pct', 'hightech_enterprises',
          'finance_va_yi', 'finance_share_of_gdp_pct', 'industry_va_yi', 'industry_share_of_gdp_pct', 'info_software_va_yi', 'info_software_share_of_gdp_pct', 'evidence', 'source_url']
    with open(os.path.join(C, 'workforce_by_city.csv'), 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fieldnames=wc, extrasaction='ignore'); w.writeheader(); w.writerows(wrows)
    # ---- 校验 ----
    pr = [r for r in rows if r['unit_type'] in ('prefecture', 'province_direct_county')]
    n = len(pr); ng = sum(1 for r in pr if r['gdp_yi']); npop = sum(1 for r in pr if r['population_wan'])
    print(f'地级单元 {n}，GDP 覆盖 {ng} ({ng/n:.1%})，人口覆盖 {npop} ({npop/n:.1%})，三产 {sum(1 for r in pr if r.get("tertiary_share") is not None)}')
    print('来源类型', {t: sum(1 for r in pr if r['source_type'] == t) for t in set(r['source_type'] for r in pr)})
    from collections import defaultdict
    sg = defaultdict(float); sp = defaultdict(float); cnt = defaultdict(int); cg = defaultdict(int); cp = defaultdict(int)
    for r in pr:
        p = r['province_adcode']; cnt[p] += 1
        if r['gdp_yi']: sg[p] += r['gdp_yi']; cg[p] += 1
        if r['population_wan']: sp[p] += r['population_wan']; cp[p] += 1
    bad = []
    for p in sorted(cnt):
        P = pv[p]
        g = float(P['gdp_yi']); po = float(P['population_wan'])
        rg = sg[p] / g if g else 0; rp = sp[p] / po if po else 0
        flag = '' if (cg[p] < cnt[p] or 0.93 < rg < 1.12) and (cp[p] < cnt[p] or 0.95 < rp < 1.05) else '  <-- 检查'
        print(f"{P['name'][:4]} 市{cnt[p]} GDP有{cg[p]} 和/省={rg:.3f}  人口有{cp[p]} 和/省={rp:.3f}{flag}")
    out = []
    for r in pr:
        if r.get('gdp_per_capita_yuan') and not (15000 < r['gdp_per_capita_yuan'] < 450000):
            out.append((r['name'], r['gdp_yi'], r['population_wan']))
    print('人均GDP异常', out)
    print('信号行', len(wrows))

if __name__ == '__main__':
    main()
