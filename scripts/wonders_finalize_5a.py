"""合并 5A 名单 + Nominatim 结果（首轮 + 复查轮）+ 区县中心兜底 + 世界遗产重合 -> scenic_5a.csv（v2，2026-11-28 按核验意见重写）
用法: python -I wonders_finalize_5a.py <5a_list_csv> <geo_json> <datav_all_json> <queries_json> <prefectures_geojson>
                                       <district_bounds_dir> <manual_geo_csv> <requery_json[,json2]|-> <out_csv> [<report_txt>]
坐标判定（全部通过才 approx=false）：
 1) OSM 类别在白名单（景点/公园/自然要素/水体/文物/保护地/宗教场所/岛屿等）；车站、道路、商铺、餐馆、学校、酒店等一律拒绝；
 2) 命中的是行政区划/聚落（boundary/administrative、place/town|village|city|hamlet|suburb…）的，点保留但 approx=true；
 3) 名称强匹配：查询词整体出现在 OSM 名称里，或 OSM 名称去掉通用后缀后（≥3 字或与查询词完全相同）出现在查询词/景区名里；
    繁体先转简体；只共享两个字的近似名（月牙山/鸣沙山月牙泉、白沙山/白沙湖、巴音乌鲁/巴音布鲁克）不算；
 4) 空间：命中点（转 GCJ-02 后）必须落在所属地级单元多边形内（外扩约 5km 容差）；直辖市及人工指定区县的，必须落在该区县多边形内（外扩约 5km）。
    不再用“距中心多少公里”判断。
兜底：一律落到区县中心（人工表 > 名单解析出的区县），中心点由 DataV GCJ-02 转为 WGS84；approx=true。
输出坐标统一为 WGS84（crs 列）。district 列：采用 OSM 点的按点所在区县多边形回填；兜底的按人工表/名单。"""
import sys, csv, json, math, os, re
from shapely.geometry import shape, Point
from shapely.prepared import prep
from opencc import OpenCC
T2S = OpenCC('t2s').convert
(list_csv, geo_json, datav_json, q_json, pref_geojson, bounds_dir, manual_csv, requery_json, out_csv) = sys.argv[1:10]
report = sys.argv[10] if len(sys.argv) > 10 else None

# ---------- 坐标系 ----------
A, EE = 6378245.0, 0.00669342162296594323
def _tlat(x, y):
    r = -100 + 2 * x + 3 * y + 0.2 * y * y + 0.1 * x * y + 0.2 * math.sqrt(abs(x))
    r += (20 * math.sin(6 * x * math.pi) + 20 * math.sin(2 * x * math.pi)) * 2 / 3
    r += (20 * math.sin(y * math.pi) + 40 * math.sin(y / 3 * math.pi)) * 2 / 3
    r += (160 * math.sin(y / 12 * math.pi) + 320 * math.sin(y * math.pi / 30)) * 2 / 3
    return r
def _tlon(x, y):
    r = 300 + x + 2 * y + 0.1 * x * x + 0.1 * x * y + 0.1 * math.sqrt(abs(x))
    r += (20 * math.sin(6 * x * math.pi) + 20 * math.sin(2 * x * math.pi)) * 2 / 3
    r += (20 * math.sin(x * math.pi) + 40 * math.sin(x / 3 * math.pi)) * 2 / 3
    r += (150 * math.sin(x / 12 * math.pi) + 300 * math.sin(x / 30 * math.pi)) * 2 / 3
    return r
def wgs2gcj(lon, lat):
    dlat, dlon = _tlat(lon - 105, lat - 35), _tlon(lon - 105, lat - 35)
    rl = lat / 180 * math.pi; m = 1 - EE * math.sin(rl) ** 2; sm = math.sqrt(m)
    dlat = dlat * 180 / ((A * (1 - EE)) / (m * sm) * math.pi); dlon = dlon * 180 / (A / sm * math.cos(rl) * math.pi)
    return lon + dlon, lat + dlat
def gcj2wgs(lon, lat):  # 迭代反解，误差 < 1m
    x, y = lon, lat
    for _ in range(5):
        gx, gy = wgs2gcj(x, y); x, y = x - (gx - lon), y - (gy - lat)
    return x, y

# ---------- 数据 ----------
rows = list(csv.DictReader(open(list_csv, encoding='utf-8')))
Q = {str(x[0]): [t for t in (x[1], x[2]) if t] for x in json.load(open(q_json, encoding='utf-8'))}
geo = json.load(open(geo_json, encoding='utf-8'))
areas = {a['adcode']: a for a in json.load(open(datav_json, encoding='utf-8'))}
name2ad = {}
for a in areas.values(): name2ad.setdefault((a['parent'], a['name']), a['adcode'])
PREF = {}
for f in json.load(open(pref_geojson, encoding='utf-8'))['features']:
    PREF[f['properties']['adcode']] = (prep(shape(f['geometry']).buffer(0.05)), f['properties']['unit_type'])
DIST = {}   # city_adcode -> [(adcode, name, prepared_geom, prepared_buffered)]
for fn in os.listdir(bounds_dir):
    if not fn.endswith('_full.json'): continue
    lst = []
    for f in json.load(open(os.path.join(bounds_dir, fn), encoding='utf-8'))['features']:
        g = shape(f['geometry'])
        lst.append((f['properties']['adcode'], f['properties']['name'], prep(g), prep(g.buffer(0.05))))
    DIST[fn.split('_')[0]] = lst
MAN = {(r['name'], r.get('city', '')): r for r in csv.DictReader(open(manual_csv, encoding='utf-8'))}
RQ = {}  # 复查轮结果；可逗号分隔多个文件。两种格式：{idx: [{query, results}]}（终端脚本）或 {"idx|query": [results]}（浏览器面板）
for fp in ([] if requery_json == '-' else requery_json.split(',')):
    d = json.load(open(fp, encoding='utf-8'))
    for k, v in d.items():
        if k.startswith('_'): continue
        if '|' in k:
            idx, q = k.split('|', 1); blocks = [{'query': q, 'results': v}]
        else:
            idx, blocks = k, [b for b in v if b['results']]
        have = {b['query'] for b in RQ.get(idx, [])}
        RQ.setdefault(idx, []).extend(b for b in blocks if b['query'] not in have)
MUNI = {'110000', '120000', '310000', '500000'}

ALLOW = ('tourism/attraction', 'tourism/museum', 'tourism/theme_park', 'tourism/zoo', 'tourism/viewpoint', 'tourism/aquarium',
         'tourism/gallery', 'leisure/park', 'leisure/nature_reserve', 'leisure/garden', 'leisure/resort', 'leisure/water_park',
         'leisure/common', 'natural/', 'water/', 'waterway/river', 'waterway/waterfall', 'waterway/canal', 'waterway/dam',
         'waterway/river_section', 'waterway/stream', 'boundary/national_park', 'boundary/protected_area', 'historic/',
         'amenity/place_of_worship', 'amenity/monastery', 'place/island', 'place/islet', 'place/locality', 'man_made/tower',
         'building/', 'landuse/religious', 'mountain_pass/')
ADMIN = ('boundary/administrative', 'place/town', 'place/village', 'place/hamlet', 'place/city', 'place/suburb', 'place/quarter',
         'place/neighbourhood', 'place/isolated_dwelling', 'place/plot', 'place/county', 'place/municipality')
SUF = ('国家级风景名胜区', '风景名胜区', '国家级自然保护区', '自然保护区', '国家森林公园', '森林公园', '世界地质公园', '国家地质公园', '地质公园',
       '景区游客中心', '游客服务中心', '游客中心', '旅游景区', '旅游区', '风景区', '游览区', '景区', '国家遗址公园', '遗址公园')

def norm(s):
    s = T2S(s or ''); s = re.sub(r'[（(].*?[)）]|\s', '', s)
    return s
def strip_suf(s):
    for x in SUF:
        if s.endswith(x) and len(s) > len(x) + 1: return s[:-len(x)]
    return s
def name_ok(nm, terms, full):
    nm = norm(nm); core = strip_suf(nm)
    if not nm: return False
    for t in terms:
        t = norm(t)
        if core == t or nm == t: return True
        if len(t) >= 3 and t in nm: return True   # 两个字的查询词（南湖、黄龙）只接受完全相等
    return len(core) >= 3 and (core in norm(full) or any(core in norm(t) for t in terms))
def which_district(city, lon, lat):
    gx, gy = wgs2gcj(lon, lat); p = Point(gx, gy)
    for ad, nm, g, _ in DIST.get(city, []):
        if g.contains(p): return ad, nm
    return None, None
def in_unit(city, dist_ad, lon, lat):
    gx, gy = wgs2gcj(lon, lat); p = Point(gx, gy)
    if dist_ad:
        for ad, nm, _, gb in DIST.get(city, []):
            if str(ad) == str(dist_ad): return gb.contains(p)
    return PREF[city][0].contains(p)
def km(a, b, c, d):
    p = math.pi / 180
    return 6371 * 2 * math.asin(math.sqrt(math.sin((d - b) * p / 2) ** 2 + math.cos(b * p) * math.cos(d * p) * math.sin((c - a) * p / 2) ** 2))

WH = {'439':['故宫'],'881':['天坛'],'880':['颐和园'],'438':['八达岭','金山岭长城','山海关','嘉峪关'],
 '1004':['明十三陵','清东陵','清西陵','明显陵','钟山'],'703':['避暑山庄'],'812':['平遥'],'1039':['云冈'],'1279':['五台山'],
 '1114':['殷墟'],'1003':['龙门石窟'],'1305':['嵩山少林'],'705':['武当山'],'778':['庐山风景'],'779':['峨眉山','乐山大佛'],
 '1001':['青城山'],'637':['九寨沟'],'638':['黄龙'],'640':['武陵源'],'547':['黄山风景区'],'1002':['皖南古村落'],'1292':['三清山'],
 '911':['武夷山'],'1113':['福建土楼'],'1541':['鼓浪屿'],'1561':['清源山'],'1334':['杭州西湖'],'813':['苏州园林'],
 '1443':['大运河'],'811':['丽江古城'],'1248':['石林','樟江','武隆','喀斯特旅游区','金佛山','漓江'],'1335':['赤水丹霞','崀山','丹霞山','龙虎山','泰宁','江郎山'],
 '1559':['梵净山'],'1509':['神农架'],'707':['布达拉宫','大昭寺'],'441':['秦始皇帝陵'],'1442':['大雁塔','麦积山','炳灵寺'],
 '1112':['开平碉楼'],'1508':['花山岩画'],'1736':['西夏陵'],'1765':['陶阳里'],'1414':['天山天池','喀拉峻','巴音布鲁克','天山托木尔'],
 '1135':['高句丽'],'704':['三孔'],'437':['泰山景区'],'912':['大足石刻'],'1606':['中华麋鹿园','黄河口']}

out, stats, rep = [], {'osm_strict': 0, 'osm_admin_approx': 0, 'fallback_district': 0, 'fallback_city': 0}, []
for i, r in enumerate(rows):
    city = r['city_adcode']; m = MAN.get((r['name'], r['city'])) or MAN.get((r['name'], ''), {})
    muni = city in MUNI
    # 参照区县：人工表 > 名单解析
    ref_ad = ref_nm = ''
    if m.get('district'):
        ref_ad = name2ad.get((int(city), m['district']))
        if not ref_ad: raise SystemExit(f'人工区县名不在 DataV 中: {r["name"]} -> {m["district"]}')
        ref_nm = m['district']
    elif r['district_adcode']:
        ref_ad, ref_nm = int(r['district_adcode']), r['district']
    enforce_dist = ref_ad if (muni or m.get('district')) else None
    terms = [t for t in (m.get('extra_queries') or '').split(';') if t] + Q[str(i)]
    # 候选：人工查询词结果 > 首轮结果 > 自动复查结果
    cands = []
    extra = [t for t in (m.get('extra_queries') or '').split(';') if t]
    for blk in sorted(RQ.get(str(i), []), key=lambda b: extra.index(b['query']) if b['query'] in extra else 99):
        for res in blk['results']:
            cands.append((blk['query'], res['lon'], res['lat'], res['category'] + '/' + res['type'], res['name'], 'v2'))
    g = geo.get(str(i))
    if g and g[0] != 'ERR':
        qt = Q[str(i)][0] if g[2] == 1 else Q[str(i)][-1]
        cands.insert(0 if not m.get('extra_queries') else len(cands), (qt, g[0], g[1], g[3], g[4] or '', 'v1'))
    if m.get('reject_v1') == 'true':
        cands = [c for c in cands if c[5] != 'v1']
    strict = admin = None; why = []
    for qt, lon, lat, cls, nm, rnd in cands:
        isadmin = cls.startswith(ADMIN)
        if cls in ('building/train_station', 'building/station') or (not isadmin and not cls.startswith(ALLOW)): why.append(f'{nm}({cls})类别不可信'); continue
        if not name_ok(nm, terms, r['name']): why.append(f'{nm}名称不符'); continue
        if not in_unit(city, enforce_dist, lon, lat): why.append(f'{nm}不在{ref_nm if enforce_dist else r["city"]}范围内'); continue
        if isadmin:
            admin = admin or (qt, lon, lat, cls, nm, rnd); continue
        strict = (qt, lon, lat, cls, nm, rnd); break
    pick = strict or admin
    if pick:
        qt, lon, lat, cls, nm, rnd = pick
        lon, lat = round(lon, 5), round(lat, 5)
        dad, dnm = which_district(city, lon, lat)
        approx = 'false' if strict else 'true'
        method = (f'Nominatim/OSM（{"首轮" if rnd == "v1" else "复查轮"}，查询“{qt}”，命中“{nm}”[{cls}]，点位于{dnm or r["city"]}）'
                  + ('' if strict else '；命中的是行政区划/聚落，只代表大致位置'))
        stats['osm_strict' if strict else 'osm_admin_approx'] += 1
        district, district_ad = (dnm or ref_nm or ''), (dad or ref_ad or '')
        dist_src = 'OSM 点所在区县多边形（DataV）' if dad else ('人工表' if m.get('district') else ('名单名称解析' if ref_ad else ''))
    else:
        if ref_ad:
            a = areas[int(ref_ad)]; stats['fallback_district'] += 1
        else:
            a = areas[int(city)]; stats['fallback_city'] += 1
        lon, lat = gcj2wgs(a['lng'], a['lat']); lon, lat = round(lon, 5), round(lat, 5)
        approx = 'true'
        method = ('；'.join(why[:3]) + '；' if why else 'Nominatim 无可用结果；') + f'兜底用{a["name"]}中心点（DataV GCJ-02 转 WGS84）'
        district, district_ad = ref_nm, ref_ad or ''
        dist_src = '人工表' if m.get('district') else ('名单名称解析' if ref_ad else '')
    ov = [k for k, kws in WH.items() if any(kw in r['name'] for kw in kws)]
    yr = r['year_rated'] if r['status'] == 'rated' else ''
    out.append(dict(name=r['name'], province=r['province'], province_adcode=r['province_adcode'], city=r['city'], city_adcode=city,
        district=district, district_adcode=district_ad, district_source=dist_src,
        year_rated=yr, year_publicized=('2026' if r['status'] != 'rated' else ''), year_note=r['year_note'], status=r['status'],
        lon=lon, lat=lat, crs='WGS84', approx=approx, coord_method=method, manual_note=m.get('note', ''), whc_overlap=';'.join(ov),
        visitors_wan='', visitors_source='', bingtuan=r['bingtuan'], list_source=r['list_source'],
        dedup_note=('同一景区在名单中按两省各列一次（黄河壶口瀑布，陕西延安·山西临汾），去重计数时算 1 家' if '壶口' in r['name'] else '')))
    if approx == 'true': rep.append(f'{i}\t{r["name"]}\t{r["city"]}\t{district}\t{method}')
with open(out_csv, 'w', newline='', encoding='utf-8') as f:
    w = csv.DictWriter(f, fieldnames=list(out[0].keys())); w.writeheader(); w.writerows(out)
print('rows', len(out), stats, 'approx', sum(o['approx'] == 'true' for o in out),
      'no_district', sum(1 for o in out if not o['district']), 'whc_overlap', sum(1 for x in out if x['whc_overlap']))
if report: open(report, 'w', encoding='utf-8').write('\n'.join(rep))
