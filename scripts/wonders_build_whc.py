"""UNESCO 世界遗产（中国，含跨境）-> world_heritage.csv
输入: raw/wonders/unesco_whc_xml/whc_cn_extract.json（官方 XML 字段原样摘录）
province: 依 UNESCO location 字段与各组成部分 POI 落点人工归省（列出全部所涉省级单元，首个为主省）。
province_primary: 代表点（lon/lat）所在省（用 provinces.geojson 多边形判定，点先转 GCJ-02），保证主省与地图点一致；
  若判出的省不在该遗产的省份列表里则报错。province 列把主省排在第一位。
用法: python -I wonders_build_whc.py <extract_json> <provinces_geojson> <out_csv>"""
import sys, json, csv, html, math
from shapely.geometry import shape, Point
A, EE = 6378245.0, 0.00669342162296594323
def wgs2gcj(lon, lat):
    x, y = lon - 105, lat - 35
    dlat = -100 + 2*x + 3*y + 0.2*y*y + 0.1*x*y + 0.2*math.sqrt(abs(x)) + (20*math.sin(6*x*math.pi) + 20*math.sin(2*x*math.pi))*2/3 \
        + (20*math.sin(y*math.pi) + 40*math.sin(y/3*math.pi))*2/3 + (160*math.sin(y/12*math.pi) + 320*math.sin(y*math.pi/30))*2/3
    dlon = 300 + x + 2*y + 0.1*x*x + 0.1*x*y + 0.1*math.sqrt(abs(x)) + (20*math.sin(6*x*math.pi) + 20*math.sin(2*x*math.pi))*2/3 \
        + (20*math.sin(x*math.pi) + 40*math.sin(x/3*math.pi))*2/3 + (150*math.sin(x/12*math.pi) + 300*math.sin(x/30*math.pi))*2/3
    rl = lat/180*math.pi; m = 1 - EE*math.sin(rl)**2; sm = math.sqrt(m)
    return lon + dlon*180/(A/sm*math.cos(rl)*math.pi), lat + dlat*180/((A*(1-EE))/(m*sm)*math.pi)
PROVS = [(f['properties']['name'], shape(f['geometry'])) for f in json.load(open(sys.argv[2], encoding='utf-8'))['features']]
def prov_of(lon, lat):
    p = Point(*wgs2gcj(lon, lat))
    for n, g in PROVS:
        if g.contains(p): return n
    best = min(PROVS, key=lambda t: t[1].distance(p))  # 海岸/岛屿点落在多边形外时取最近省
    return best[0] if best[1].distance(p) < 0.05 else None
d = json.load(open(sys.argv[1], encoding='utf-8'))
cols = d['columns']; rows = [dict(zip(cols, r)) for r in d['rows']]
CAT = {'Cultural': '文化', 'Natural': '自然', 'Mixed': '混合'}
PROV = {
 '1442':'陕西省;河南省;甘肃省;新疆维吾尔自治区','437':'山东省',
 '438':'北京市;天津市;河北省;山西省;内蒙古自治区;辽宁省;吉林省;山东省;河南省;湖北省;湖南省;四川省;陕西省;甘肃省;青海省;宁夏回族自治区;新疆维吾尔自治区',
 '439':'北京市;辽宁省','440':'甘肃省','441':'陕西省','449':'北京市','637':'四川省','638':'四川省','640':'湖南省','703':'河北省','704':'山东省',
 '705':'湖北省','707':'西藏自治区','778':'江西省','779':'四川省','812':'山西省','813':'江苏省','880':'北京市','881':'北京市','912':'重庆市',
 '1001':'四川省','1002':'安徽省','1003':'河南省','1004':'江苏省;北京市;河北省;湖北省;辽宁省','1039':'山西省','1110':'澳门特别行政区',
 '1114':'河南省','1135':'吉林省;辽宁省','1213':'四川省','1112':'广东省','1113':'福建省','1292':'江西省','1279':'山西省',
 '1335':'湖南省;广东省;福建省;江西省;浙江省;贵州省','1305':'河南省','1083':'云南省','1334':'浙江省','1388':'云南省','1389':'内蒙古自治区',
 '1414':'新疆维吾尔自治区','1111':'云南省','547':'安徽省','811':'云南省','1248':'贵州省;云南省;重庆市;广西壮族自治区',
 '1474':'湖南省;湖北省;贵州省','1508':'广西壮族自治区','1540':'青海省','1541':'福建省',
 '1443':'江苏省;浙江省;北京市;天津市;河北省;山东省;河南省;安徽省','1559':'贵州省','911':'福建省;江西省','1592':'浙江省','1561':'福建省',
 '1509':'湖北省','1665':'云南省','1714':'北京市','1638':'内蒙古自治区','1736':'宁夏回族自治区','1765':'江西省',
 '1606':'江苏省;上海市;山东省;河北省;辽宁省'}
NAME_FIX = {'1039': ('云冈石窟', 'UNESCO 中文 XML 原文作“云岗石窟”，按国家文物局通行写法改为“云冈石窟”'),
            '1002': ('皖南古村落－西递、宏村', 'UNESCO 中文 XML 原文名称带“（2000年）”后缀，已去掉')}
ZH_FILL = {'1442':'丝绸之路：长安—天山廊道的路网','1414':'新疆天山','1111':'红河哈尼梯田文化景观','1540':'青海可可西里',
           '1541':'鼓浪屿：历史国际社区','1443':'中国大运河'}
MEDOID_OVERRIDE = {'439': (116.39715, 39.91712, '取北京故宫组成部分点（UNESCO POI）')}
out = []
for r in rows:
    i = r['id_number']
    name_cn = r['site_zh_unesco'] or ZH_FILL[i]
    if i in NAME_FIX: name_cn = NAME_FIX[i][0]
    lon, lat, cnote = r['lon_medoid'], r['lat_medoid'], 'UNESCO POI 中最接近中国境内各点均值的组成部分点'
    if i in MEDOID_OVERRIDE: lon, lat, cnote = MEDOID_OVERRIDE[i]
    if r['n_poi_cn'] == 1: cnote = 'UNESCO 唯一 POI'
    notes = []
    if r['transnational'] == '1': notes.append('跨境项目（' + r['iso_code'] + '），坐标仅取中国境内组成部分')
    if r['extension'] == '1' or r['secondary_dates']: notes.append('扩展/边界调整年份：' + (r['secondary_dates'] or '有'))
    if r['dossier'] != i: notes.append('档案号 ' + r['dossier'])
    if i in NAME_FIX: notes.append(NAME_FIX[i][1])
    plist = PROV[i].split(';')
    pp = prov_of(float(lon), float(lat))
    if pp not in plist: raise SystemExit(f'{i} 代表点所在省 {pp} 不在省份列表 {plist}')
    if pp != plist[0]: notes.append(f'代表点在{pp}，主省由{plist[0]}改为{pp}（与地图点一致）')
    plist = [pp] + [x for x in plist if x != pp]
    out.append(dict(id_no=i, name_cn=name_cn, name_en=html.unescape(r['site_en']).replace('<em>','').replace('</em>',''),
        category=CAT[r['category']], year_inscribed=r['date_inscribed'], lon=lon, lat=lat, province=';'.join(plist),
        province_primary=pp, criteria=r['criteria_txt'], transboundary=r['transnational'],
        states_iso=r['iso_code'], extension_years=r['secondary_dates'], n_components_cn=r['n_poi_cn'],
        lon_mean=r['lon_mean'], lat_mean=r['lat_mean'], coord_method=cnote,
        name_cn_source='UNESCO 中文名录 /zh/list/xml' if r['site_zh_unesco'] else '人工补（UNESCO 中文 XML 该条 site 为空）',
        source_url='https://whc.unesco.org/en/list/' + i, notes='；'.join(notes)))
out.sort(key=lambda x: (int(x['year_inscribed']), int(x['id_no'])))
with open(sys.argv[3], 'w', newline='', encoding='utf-8') as f:
    w = csv.DictWriter(f, fieldnames=list(out[0].keys())); w.writeheader(); w.writerows(out)
from collections import Counter
print('rows', len(out), Counter(x['category'] for x in out), 'transboundary', sum(x['transboundary']=='1' for x in out))
