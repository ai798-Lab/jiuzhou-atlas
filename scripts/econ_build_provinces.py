"""组装 provinces.csv（2025 年）。
用法: python -I econ_build_provinces.py <project_root>
输入: data/clean/econ/_prov_extract.jsonl（公报抽取）、七普公报第六号 HTML、geo provinces.geojson、
      以及本脚本内 OVERRIDES（逐条写明出处的人工补录值）。
"""
import sys, os, json, csv, re, math
from bs4 import BeautifulSoup
from pyproj import Geod

ROOT = sys.argv[1]
C = os.path.join(ROOT, 'data/clean/econ')
RAW = os.path.join(ROOT, 'data/raw/econ')
USD_CNY = 7.1429        # 国家统计局《2025年统计公报》：全年人民币平均汇率 1 美元兑 7.1429 元
HKD_PER_CNY = 1.0845    # 香港政府统计处《香港统计年刊2026》表10.15：2025 年平均 1 人民币 = 1.0845 港元
MOP_PER_HKD = 1.03      # 澳门元与港元法定联系汇率 1 港元 = 1.03 澳门元（澳门金融管理局）
TWD_PER_USD = 31.19     # 中华经济研究院整理、引用台湾地区主计总处 2026-08-14 发布：2025 年新台币兑美元平均汇率

# ---- 人工补录（公报页面为图片/被反爬，或抽取失败），每条都有原文出处 ----
OVERRIDES = {
    '640000': dict(gdp_yi=5696.49, primary_yi=469.86, secondary_yi=2360.38, tertiary_yi=2866.25, income=35184.0,
                   pop_wan=732.0, urban_rate=69.13,
                   url='https://tj.nx.gov.cn/zzb/tjgb/202604/t20260409_5213277.html',
                   note='宁夏公报正文为图片：GDP/三产/收入取宁夏统计局《2025年全区经济稳中有进 进中提质》https://tj.nx.gov.cn/tjxx/202601/t20260123_5148302.html；常住人口732万人取公报图片OCR；城镇化率69.13%取宁夏日报刊发的公报全文 https://szb.nxrb.cn/nxrb/pc/con/202604/08/content_194869.html'),
    '630000': dict(gdp_yi=4121.84, primary_yi=398.51, secondary_yi=1719.86, tertiary_yi=2003.48, income=31661.0,
                   pop_wan=592.0, urban_rate=64.70,
                   url='http://tjj.qinghai.gov.cn/infoAnalysis/tjMessage/202601/t20260127_393049.html',
                   note='青海统计局站点有反爬(412)，数值取搜索引擎收录的青海统计局原文：GDP与三产《2025年全年全省生产总值初步核算结果》；收入《2025年全省经济运行情况》t20260127_393085；人口与城镇化率《2025年全省常住人口状况及结构特征》t20260304_394091'),
    '220000': dict(income=32881.0, note_extra='吉林公报只列城镇/农村收入；全体居民人均可支配收入32881元取国家统计局吉林调查总队数据（新华网 2026-01-22 http://www.jl.xinhuanet.com/20260122/70b9683d74c440f2a9b2dde36f239b15/c.html）'),
    '440000': dict(income=53669.0, note_extra='广东公报PDF文字层不可抽取；收入53669元取国家统计局广东调查总队 https://gdzd.stats.gov.cn/sjfb/sjjd/202601/t20260120_182629_mo.html'),
    '520000': dict(urban_rate=57.66),   # 公报原文：城镇常住人口2224万人，占年末常住人口的比重为57.66%
    '370000': dict(gdp_yi=103197.5),    # 公报原文：全年实现地区生产总值103197.5亿元
    '310000': dict(urban_rate=89.94, note_extra='上海统计公报未写城镇化率；89.94%取上海市统计局《上海市2025年全国1%人口抽样调查主要数据公报》“居住在城镇的人口为2234万人，占89.94%”（2025年11月1日零时口径）https://tjj.sh.gov.cn/cmsres/e1/e13781fcde1246beb5034aa91ffab8f2/6583f56408ca0d207cbc360129165c03.pdf ，与《中国统计年鉴2026》所列上海2025年末城镇化率89.94%一致（人民日报海外版2026-11-19 http://yn.people.com.cn/n2/2026/1119/c378440-41754766.html）'),
}
DERIVED_URBAN = {'610000': (2644, 3936)}  # 陕西公报只给城镇人口2644万人/常住人口3936万人，城镇化率由两者相除

def college():
    s = BeautifulSoup(open(os.path.join(RAW, 'nbs_census7_bulletin6/t20230206_1902006.html'), 'rb').read().decode('utf-8', 'ignore'), 'html.parser')
    tb = s.find_all('table')[0]
    out = {}
    for tr in tb.find_all('tr')[1:]:
        c = [td.get_text(strip=True) for td in tr.find_all(['td', 'th'])]
        if len(c) >= 2 and c[1].isdigit():
            out[re.sub(r'\s|　', '', c[0])] = int(c[1])
    return out

def areas():
    g = json.load(open(os.path.join(ROOT, 'data/clean/geo/provinces.geojson')))
    geod = Geod(ellps='WGS84')
    from shapely.geometry import shape
    out = {}
    for f in g['features']:
        geom = shape(f['geometry'])
        a = abs(geod.geometry_area_perimeter(geom)[0]) / 1e6
        out[f['properties']['adcode']] = a
    return out

def main():
    units = list(csv.DictReader(open(os.path.join(C, '_divisions_raw.csv'), encoding='utf-8')))
    prov = [u for u in units if u['level'] == 'province']
    ex = {json.loads(l)['adcode']: json.loads(l) for l in open(os.path.join(C, '_prov_extract.jsonl'), encoding='utf-8')}
    col = college(); ar = areas()
    rows = []
    for p in prov:
        ad, nm = p['adcode'], p['name']
        if nm == '台湾省' or ad == '710000':
            nm = '台湾省'
        d = dict(ex.get(ad, {}))
        notes = []; est = []
        ov = OVERRIDES.get(ad, {})
        for k, v in ov.items():
            if k not in ('note', 'note_extra', 'url'):
                d[k] = v
        r = dict(adcode=ad, name=nm, year=2025)
        if ad in ('810000', '820000', '710000'):
            rows.append(r); continue
        gdp = d.get('gdp_yi'); pop = d.get('pop_wan')
        r['population_wan'] = pop
        r['gdp_yi'] = gdp
        if d.get('gdp_pc'):
            r['gdp_per_capita_yuan'] = round(d['gdp_pc'])
        elif gdp and pop:
            r['gdp_per_capita_yuan'] = round(gdp * 1e8 / (pop * 1e4))
            notes.append('人均GDP=GDP/年末常住人口（公报未给或未抽到）')
        pr, se, te = d.get('primary_yi'), d.get('secondary_yi'), d.get('tertiary_yi')
        if gdp and pr is not None and se is not None and te is None:
            te = gdp - pr - se; notes.append('第三产业=GDP-一产-二产')
        if gdp and pr is not None and se is not None and te is not None:
            r['primary_share'] = round(pr / gdp * 100, 2)
            r['secondary_share'] = round(se / gdp * 100, 2)
            r['tertiary_share'] = round(te / gdp * 100, 2)
        ur = d.get('urban_rate')
        if ur is None and ad in DERIVED_URBAN:
            a, b = DERIVED_URBAN[ad]; ur = round(a / b * 100, 2); notes.append(f'城镇化率=城镇人口{a}万/常住人口{b}万')
        r['urbanization_rate'] = ur
        r['disposable_income_per_capita_yuan'] = d.get('income')
        key = re.sub(r'(省|市|自治区|壮族自治区|回族自治区|维吾尔自治区)$', '', nm)
        key = {'内蒙古自治': '内蒙古', '广西壮族': '广西', '宁夏回族': '宁夏', '新疆维吾尔': '新疆'}.get(key, key)
        for k2 in col:
            if k2 and (k2 == key or key.startswith(k2)):
                r['college_per_100k'] = col[k2]
        if ad in ar:
            r['area_km2'] = round(ar[ad]); est.append('area_km2')
        url = ov.get('url') or d.get('url', '')
        src = f"{d.get('title','')} {url}".strip()
        if ov.get('note'): src = ov['note']
        if ov.get('note_extra'): notes.append(ov['note_extra'])
        if 'sina' in url or 'toutiao' in url:
            notes.append('原文为省统计局公报全文转载页（官方站点检索未命中），数值与公报一致性待人工复核')
        r['source_note'] = '；'.join([src] + notes + ['七普大学文化程度：第七次全国人口普查公报（第六号）'])
        r['estimated'] = bool(est); r['estimated_fields'] = ','.join(est)
        r['estimate_method'] = 'area_km2 由 data/clean/geo/provinces.geojson（DataV/高德边界，GCJ-02 未转换）在 WGS84 椭球上算测地面积，非官方面积' if est else ''
        rows.append(r)
    # ---- 港澳台 ----
    byad = {r['adcode']: r for r in rows}
    hk = byad['810000']; hk['name'] = '香港特别行政区'
    hk_gdp_hkd_m = 3329843
    hk.update(population_wan=750.87, gdp_yi=round(hk_gdp_hkd_m / HKD_PER_CNY / 100, 2),
              gdp_per_capita_yuan=round(444044 / HKD_PER_CNY), primary_share=0.0, secondary_share=6.4, tertiary_share=93.6,
              urbanization_rate=None, disposable_income_per_capita_yuan=None, college_per_100k=None, area_km2=1115,
              estimated=True, estimated_fields='primary_share', estimate_method='primary_share：原文“农业、渔业、采矿及采石业”占比标为§(少于0.05%)，记为0',
              source_note=('香港政府统计处《香港统计年刊2026》(B10100032026AN26)：2025年本地生产总值(当时市价)3,329,843百万港元，人均444,044港元；'
                           '2025年年底人口7,508.7千人(政府统计处 scode150 人口估计)；陆地面积1,115平方公里(表17.12)；'
                           '产业占比为2024年(表4.7，以基本价格计)：农渔矿§(<0.05%)记0，制造1.0+水电燃气1.1+建造4.3=6.4，服务93.6；'
                           f'港元折人民币用同书表10.15 2025年平均汇率 1人民币={HKD_PER_CNY}港元；无“人均可支配收入”和七普口径数据，留空'))
    mo = byad['820000']; mo['name'] = '澳门特别行政区'
    mop_per_cny = MOP_PER_HKD * HKD_PER_CNY
    mo.update(population_wan=68.89, gdp_yi=round(418040 / mop_per_cny / 100, 2),
              gdp_per_capita_yuan=round(607263 / mop_per_cny), primary_share=0.0, secondary_share=4.9, tertiary_share=95.1,
              urbanization_rate=None, disposable_income_per_capita_yuan=None, college_per_100k=None, area_km2=33.4,
              estimated=False, estimated_fields='', estimate_method='',
              source_note=('澳门统计暨普查局《澳门特区资料2025年主要指标》(C_MN_PUB_2026_Y)：2025年本地生产总值(当年价格)418,040百万澳门元，人均607,263澳门元，土地面积33.4平方公里；'
                           '2025年终总人口68.89万人(统计暨普查局《2025年全年及第四季人口统计》)；产业结构为2024年(初步)：第二产业4.9%、第三产业95.1%；'
                           f'澳门元折人民币：1港元=1.03澳门元(联系汇率) × 1人民币=1.0845港元(香港统计年刊2026表10.15)，即1人民币≈{mop_per_cny:.4f}澳门元'))
    tw = byad['710000']; tw['name'] = '台湾省'
    tw_gdp_twd_bn = 28715
    tw_gdp_cny_yi = tw_gdp_twd_bn * 1e9 / TWD_PER_USD * USD_CNY / 1e8
    tw_pop = 2329.9132
    tw.update(population_wan=round(tw_pop, 2), gdp_yi=round(tw_gdp_cny_yi, 2),
              gdp_per_capita_yuan=round(tw_gdp_cny_yi * 1e8 / (tw_pop * 1e4)),
              primary_share=1.44, secondary_share=43.45, tertiary_share=55.10,
              urbanization_rate=None, disposable_income_per_capita_yuan=None, college_per_100k=None,
              area_km2=round(ar.get('710000', 0)) or None,
              estimated=True, estimated_fields='gdp_per_capita_yuan,area_km2',
              estimate_method='人均GDP=折算GDP/2025年底户籍人口；area_km2 由 geo provinces.geojson 测地面积计算',
              source_note=('【口径提示】台湾 population_wan 为户籍人口，其他单元均为常住人口，跨单元比较人口或人均值时需注意；' '台湾地区主计总处《国民所得统计及国内经济情势展望》(2026-08-14)经中华经济研究院《台湾重要经济变动指标》(2026-11)转载：2025年名目GDP 28,715十亿新台币，'
                           '农业1.44%、工业43.45%、服务业55.10%，新台币兑美元平均31.19；'
                           f'折人民币 = 新台币/31.19×{USD_CNY}(国家统计局2025年统计公报美元年平均汇率)；'
                           '人口：台湾地区内务主管部门户籍统计，2025年12月底23,299,132人(新华社2026-01-09报道 http://tw-app.people.cn/n1/2026/0109/c14657-40642355.html)；'
                           '城镇化率、人均可支配收入、七普口径无同口径数据，留空'))
    cols = ['adcode', 'name', 'year', 'population_wan', 'gdp_yi', 'gdp_per_capita_yuan', 'primary_share', 'secondary_share',
            'tertiary_share', 'urbanization_rate', 'disposable_income_per_capita_yuan', 'college_per_100k', 'area_km2',
            'estimated', 'estimated_fields', 'estimate_method', 'source_note']
    with open(os.path.join(C, 'provinces.csv'), 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fieldnames=cols, extrasaction='ignore'); w.writeheader()
        for r in rows: w.writerow(r)
    # 校验
    ml = [r for r in rows if r['adcode'] not in ('810000', '820000', '710000')]
    sg = sum(r['gdp_yi'] or 0 for r in ml); sp = sum(r['population_wan'] or 0 for r in ml)
    print('rows', len(rows))
    print(f'31省GDP合计 {sg:.1f} 亿元 vs 全国 1401879 亿元，差 {(sg/1401879-1)*100:+.2f}%')
    print(f'31省常住人口合计 {sp:.1f} 万人 vs 全国年末 140489 万人，差 {(sp/140489-1)*100:+.2f}%')
    miss = {c: [r['name'] for r in rows if r.get(c) in (None, '')] for c in cols[3:13]}
    for c, v in miss.items():
        if v: print('缺', c, v)

if __name__ == '__main__':
    main()
