"""独立核验脚本：不复用 build_grid 的任何模块，只读 web/data/*.json 和 data/clean 原始表。"""
import json, csv, os, sys, random, re, math
from collections import defaultdict, Counter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
W = os.path.join(ROOT, 'web', 'data')
C = os.path.join(ROOT, 'data', 'clean')

def load(n):
    return json.load(open(os.path.join(W, n), encoding='utf-8'))

g = load('grid.json')
cols = g['cols']; D = g['dict']; N = g['n']
cities = load('cities.json'); provs = load('provinces.json')

def num(x):
    try:
        return float(x)
    except Exception:
        return None

pcsv = {r['adcode']: r for r in csv.DictReader(open(os.path.join(C, 'econ', 'provinces.csv'), encoding='utf-8'))}
fcsv = {r['adcode']: r for r in csv.DictReader(open(os.path.join(C, 'econ', 'prefectures.csv'), encoding='utf-8'))}

print('== 1. 省人口/GDP 格子合计 vs provinces.csv ==')
pop = defaultdict(float); gdp = defaultdict(float)
for i in range(N):
    p = cols['p'][i]
    if p < 0:
        if cols['pop'][i] or cols['gdp'][i]:
            print('  海格有人口/GDP', i, cols['pop'][i], cols['gdp'][i])
        continue
    pc = D['prov'][p]
    pop[pc] += cols['pop'][i] or 0
    gdp[pc] += cols['gdp'][i] or 0
pjson = {x['adcode']: x for x in provs}
tp = tg = cp = cg = 0
bad = []
for ad in sorted(set(list(pop) + list(pjson))):
    st = pjson.get(ad, {}).get('stats', {})
    ref_p = num(pcsv[ad]['population_wan']) if ad in pcsv else st.get('population_wan')
    ref_g = num(pcsv[ad]['gdp_yi']) if ad in pcsv else st.get('gdp_yi')
    gp = pop[ad] / 1e4; gg = gdp[ad] / 1e4
    ep = (gp / ref_p - 1) * 100 if ref_p else None
    eg = (gg / ref_g - 1) * 100 if ref_g else None
    if ad in pcsv and ad not in ('710000', '810000', '820000'):
        tp += gp; tg += gg; cp += ref_p; cg += ref_g
    flag = (ep is None or abs(ep) > 1 or eg is None or abs(eg) > 1)
    line = f'  {ad} {pjson.get(ad,{}).get("name")} pop {gp:.2f}/{ref_p} ({ep if ep is None else round(ep,4)}%) gdp {gg:.2f}/{ref_g} ({eg if eg is None else round(eg,4)}%)'
    if flag: bad.append(line)
    if ad in ('710000', '810000', '820000', '540000', '650000'): print(line)
print(f'  31 省合计 pop {tp:.2f} vs {cp:.2f} ({(tp/cp-1)*100:.4f}%), gdp {tg:.2f} vs {cg:.2f} ({(tg/cg-1)*100:.4f}%)')
print('  误差>1% 的省：', bad or '无')
print('  provinces.csv 行数', len(pcsv), 'provinces.json', len(provs))
# provinces.json stats vs csv
for ad, r in pcsv.items():
    st = pjson.get(ad, {}).get('stats', {})
    for k in ('population_wan', 'gdp_yi', 'urbanization_rate', 'disposable_income_per_capita_yuan'):
        a = num(r.get(k)); b = st.get(k)
        if (a is None) != (b is None) or (a is not None and abs(a - b) > 1e-6):
            print('  provinces.json 与 csv 不一致', ad, k, a, b)

print('\n== 2. 地级单元核对 ==')
cj = {x['adcode']: x for x in cities}
pref_pop = defaultdict(float); pref_gdp = defaultdict(float); pref_n = Counter(); pref_est = defaultdict(int)
for i in range(N):
    f = cols['f'][i]
    if f < 0: continue
    ad = D['pref'][f]
    pref_pop[ad] += cols['pop'][i] or 0; pref_gdp[ad] += cols['gdp'][i] or 0; pref_n[ad] += 1
    pref_est[ad] |= cols['est'][i]
missing_cells = [a for a in cj if pref_n[a] == 0]
print('  无格子的地级单元', missing_cells)
mism = []
for ad, x in cj.items():
    st = x.get('stats') or {}
    r = fcsv.get(ad)
    if r:
        for k in ('population_wan', 'gdp_yi'):
            a = num(r[k]); b = st.get(k)
            if (a is None) != (b is None) or (a is not None and abs(a - b) > 1e-6):
                mism.append((ad, x['name'], k, a, b))
print('  cities.json 与 prefectures.csv 人口/GDP 不一致：', mism[:20], len(mism))
# 格子合计 vs 城市数据（非估算）
dev = []
for ad, x in cj.items():
    st = x.get('stats') or {}
    est = x.get('estimates') or {}
    for k, s in (('population_wan', pref_pop), ('gdp_yi', pref_gdp)):
        ref = st.get(k)
        if ref is None:
            ref = (est.get(k) or {}).get('value') if isinstance(est, dict) else None
        if ref:
            e = (s[ad] / 1e4 / ref - 1) * 100
            if abs(e) > 5: dev.append((ad, x['name'], k, round(s[ad] / 1e4, 1), ref, round(e, 1)))
print('  格子合计与城市数偏差>5%（单元数）：', len(dev))
for d in sorted(dev, key=lambda t: -abs(t[-1]))[:25]: print('   ', d)

samples = ['500000', '810000', '429004', '659001', '130500', '440300', '650100', '540400', '460400']
for ad in samples:
    x = cj.get(ad)
    if not x: print('  无', ad); continue
    r = fcsv.get(ad, {})
    print(f'  {ad} {x["name"]} type={x.get("unit_type")} stats pop={x["stats"].get("population_wan")} gdp={x["stats"].get("gdp_yi")} | csv pop={r.get("population_wan")} gdp={r.get("gdp_yi")} est_csv={r.get("estimated")}/{r.get("estimated_fields")} status={r.get("data_status")} | json est={x.get("estimated_fields")} estimates={x.get("estimates")} status={x.get("data_status")} | grid pop={pref_pop[ad]/1e4:.2f} gdp={pref_gdp[ad]/1e4:.2f} cells={pref_n[ad]} est_bits={pref_est[ad]}')

# 估算标记一致性：stats 为空的单元，格子 est 位应置；stats 有值的不应估算
inc = []
for ad, x in cj.items():
    st = x.get('stats') or {}
    if pref_n[ad] == 0: continue
    pe = st.get('population_wan') is None; ge = st.get('gdp_yi') is None
    if pe and not (pref_est[ad] & 1): inc.append((ad, x['name'], 'pop 缺但格子无 est'))
    if ge and not (pref_est[ad] & 2): inc.append((ad, x['name'], 'gdp 缺但格子无 est'))
    if (not pe and not ge) and pref_est[ad]: inc.append((ad, x['name'], f'数据齐但格子 est={pref_est[ad]}'))
print('  估算标记不一致：', inc[:30], len(inc))
nullpop = [x['name'] for x in cities if (x.get('stats') or {}).get('population_wan') is None]
nullgdp = [x['name'] for x in cities if (x.get('stats') or {}).get('gdp_yi') is None]
print('  stats 人口为空', len(nullpop), '；GDP 为空', len(nullgdp), nullgdp)

print('\n== 6. 视角非空率（陆地格） ==')
land = [i for i in range(N) if cols['p'][i] >= 0]
lenses = load('lenses.json')
pref_by = {x['adcode']: x for x in cities}
for L in lenses:
    f = L['field']
    nn = 0
    for i in land:
        v = None
        if f in ('terrain',): v = cols['t'][i]
        elif f == 'land': v = cols['l'][i] if cols['l'][i] >= 0 else None
        elif f == 'elev_m': v = cols['e'][i]
        elif f == 'relief_m': v = cols['rel'][i]
        elif f == 'crop_pct': v = cols['crop'][i]
        elif f == 'built_pct': v = cols['built'][i]
        elif f in ('pop_density',): v = cols['pop'][i]
        elif f in ('gdp_density',): v = cols['gdp'][i]
        elif f.startswith('pref.'):
            k = f[5:]; c = pref_by.get(D['pref'][cols['f'][i]]) if cols['f'][i] >= 0 else None
            v = (c or {}).get('stats', {}).get(k)
            if v is None: v = pjson[D['prov'][cols['p'][i]]]['stats'].get(k)
        elif f.startswith('prov.'):
            v = pjson[D['prov'][cols['p'][i]]]['stats'].get(f[5:])
        elif f.startswith('features:'):
            bits = sum(g['feature_bits'][b] for b in f[9:].split('|'))
            v = 1 if cols['ft'][i] & bits else None
        elif f == 'city.clusters':
            c = pref_by.get(D['pref'][cols['f'][i]]); v = (c or {}).get('clusters') or None
        elif f == 'city.specialty':
            c = pref_by.get(D['pref'][cols['f'][i]]); v = (c or {}).get('specialty') or None
        if v is not None: nn += 1
    print(f'  {L["id"]:14s} {f:42s} 非空 {nn/len(land)*100:5.1f}%')

print('\n== 3. 合规 ==')
def provof(lon, lat, r=0.3):
    out = Counter()
    for i in range(N):
        if abs(cols['lon'][i] / 100 - lon) <= r and abs(cols['lat'][i] / 100 - lat) <= r:
            out[D['prov'][cols['p'][i]] if cols['p'][i] >= 0 else 'sea'] += 1
    return dict(out)
for nm, lon, lat, r in [('藏南(达旺)', 91.86, 27.59, 0.4), ('藏南(中部)', 94.0, 28.2, 0.6), ('藏南(东)', 96.0, 28.0, 0.4), ('阿克赛钦', 79.5, 35.2, 0.6),
                        ('台北', 121.5, 25.03, 0.3), ('台湾中部', 120.9, 23.8, 0.5), ('海南岛', 109.8, 19.2, 0.5), ('西沙永兴岛', 112.33, 16.83, 0.3),
                        ('南沙永暑礁', 112.89, 9.55, 0.4), ('曾母暗沙', 112.28, 3.97, 0.4), ('黄岩岛', 117.75, 15.15, 0.3), ('钓鱼岛', 123.47, 25.74, 0.3),
                        ('香港', 114.17, 22.32, 0.15), ('澳门', 113.55, 22.17, 0.1)]:
    print(f'  {nm}: {provof(lon, lat, r)}')
la = load('layers.json')
print('  border 折线数', len(la['border']), 'nanhai_inset keys', list(la['nanhai_inset'].keys()), 'lines', len(la['nanhai_inset']['lines']), 'islands', len(la['nanhai_inset'].get('islands', [])))
names = sorted({r['name'] for r in la['rivers'] if r['name']})
print('  河名', len(names), names)
print('  无名河段', sum(1 for r in la['rivers'] if not r['name']))
tif = [os.path.join(dp, f) for dp, _, fs in os.walk(os.path.join(ROOT, 'web')) for f in fs if f.lower().endswith(('.tif', '.tiff'))]
print('  web 下 tif', tif)
bad_keys = re.compile(r'religio|ethnic|nation_?ality|宗教|民族|minority', re.I)
hits = []
def walk(o, path, fn):
    if isinstance(o, dict):
        for k, v in o.items():
            if bad_keys.search(str(k)): hits.append((fn, path + '/' + k))
            walk(v, path + '/' + str(k), fn)
    elif isinstance(o, list):
        for j, v in enumerate(o): walk(v, path, fn)
for fn in os.listdir(W):
    if fn.endswith('.json'): walk(load(fn), '', fn)
print('  宗教/民族字段名命中', hits)


# ---------- 4. 栅格独立抽查 ----------
def raster_check():
    import numpy as np, rasterio
    from pyproj import Transformer
    from shapely.geometry import Polygon, Point
    from shapely import contains_xy
    fwd = Transformer.from_crs('EPSG:4326', g['proj4'], always_xy=True)
    inv = Transformer.from_crs(g['proj4'], 'EPSG:4326', always_xy=True)
    hk = g['hex_km']; R = hk / math.sqrt(3)
    lc_names = {1: 'cropland', 2: 'forest', 3: 'grassland', 4: 'shrub', 5: 'bare', 6: 'snow', 7: 'water', 8: 'wetland', 9: 'urban'}
    print('\n== 4. 栅格抽查 ==')
    elev = rasterio.open(os.path.join(C, 'geo', 'elevation.tif')); lcr = rasterio.open(os.path.join(C, 'geo', 'landcover.tif'))
    ea = elev.read(1); la_ = lcr.read(1)
    # 轴坐标->xy 与 lon/lat 列自洽性
    errs = []
    for i in random.Random(1).sample(range(N), 300):
        q, r = cols['q'][i], cols['r'][i]
        x = hk * (q + r / 2); y = hk * math.sqrt(3) / 2 * r
        lon, lat = inv.transform(x, y)
        errs.append(max(abs(lon - cols['lon'][i] / 100), abs(lat - cols['lat'][i] / 100)))
    print('  格心 lon/lat 与轴坐标反算最大偏差（度）', round(max(errs), 4))
    idx = {(cols['q'][i], cols['r'][i]): i for i in range(N)}
    targets = [('珠峰', 86.925, 27.988), ('四川盆地遂宁', 105.59, 30.53), ('四川盆地南充', 106.1, 30.8), ('塔克拉玛干腹地', 83.5, 39.0),
               ('北京城区', 116.40, 39.91), ('呼伦贝尔草原', 119.5, 49.0), ('长江口崇明', 121.5, 31.6)]
    for nm, lon, lat in targets:
        x, y = fwd.transform(lon, lat)
        rf = y / (hk * math.sqrt(3) / 2); qf = x / hk - rf / 2
        # cube round
        xq, zq = qf, rf; yq = -xq - zq
        rx, ry, rz = round(xq), round(yq), round(zq)
        dx, dy, dz = abs(rx - xq), abs(ry - yq), abs(rz - zq)
        if dx > dy and dx > dz: rx = -ry - rz
        elif dy > dz: ry = -rx - rz
        else: rz = -rx - ry
        q, r = rx, rz
        i = idx.get((q, r))
        if i is None: print('  ', nm, '无格'); continue
        cx = hk * (q + r / 2); cy = hk * math.sqrt(3) / 2 * r
        poly = Polygon([(cx + R * math.cos(math.radians(30 + 60 * k)), cy + R * math.sin(math.radians(30 + 60 * k))) for k in range(6)])
        def sample(src, arr):
            tr = src.transform
            c0 = int((lon - 0.5 - tr.c) / tr.a); c1 = int((lon + 0.5 - tr.c) / tr.a)
            r0 = int((lat + 0.5 - tr.f) / tr.e); r1 = int((lat - 0.5 - tr.f) / tr.e)
            sub = arr[r0:r1, c0:c1]
            LON, LAT = np.meshgrid(tr.c + (np.arange(c0, c1) + 0.5) * tr.a, tr.f + (np.arange(r0, r1) + 0.5) * tr.e)
            X, Y = fwd.transform(LON, LAT)
            m = contains_xy(poly, X, Y)
            return sub[m]
        ev = sample(elev, ea); ev = ev[ev != elev.nodata].astype(float)
        lv = sample(lcr, la_); lv = lv[(lv != 255) & (lv != 0)]
        cnt = Counter(lv.tolist()); tot = sum(cnt.values())
        mode = lc_names.get(cnt.most_common(1)[0][0]) if cnt else None
        fr = {lc_names[k]: round(v / tot * 100, 1) for k, v in cnt.most_common(4)}
        print(f'  {nm} ({q},{r}) 独立: 海拔均值 {ev.mean():.0f} 标准差 {ev.std():.0f} 众数 {mode} {fr} | grid: e={cols["e"][i]} rel={cols["rel"][i]} l={D["land"][cols["l"][i]] if cols["l"][i]>=0 else None} crop={cols["crop"][i]} built={cols["built"][i]} terrain={D["terrain"][cols["t"][i]]} pref={D["pref"][cols["f"][i]]}')

raster_check()


# ---------- 5. 奇观、设施落格 ----------
def point_check():
    from pyproj import Transformer
    fwd = Transformer.from_crs('EPSG:4326', g['proj4'], always_xy=True)
    hk = g['hex_km']
    def cell_of(lon, lat):
        x, y = fwd.transform(lon, lat)
        rf = y / (hk * math.sqrt(3) / 2); qf = x / hk - rf / 2
        xq, zq = qf, rf; yq = -xq - zq
        rx, ry, rz = round(xq), round(yq), round(zq)
        dx, dy, dz = abs(rx - xq), abs(ry - yq), abs(rz - zq)
        if dx > dy and dx > dz: rx = -ry - rz
        elif dy > dz: ry = -rx - rz
        else: rz = -rx - ry
        return rx, rz
    idx = {(cols['q'][i], cols['r'][i]): i for i in range(N)}
    fb = g['feature_bits']
    print('\n== 5. 奇观/设施落格 ==')
    w = load('wonders.json')
    bad = []
    for x in w:
        q, r = cell_of(*x['lonlat'])
        i = idx.get((q, r))
        okc = [q, r] == list(x['cell'])
        bit = i is not None and bool(cols['ft'][i] & fb['wonder'])
        if not okc or not bit: bad.append((x['id'], x['name'], x['cell'], (q, r), bit))
    print('  奇观 cell 与 lonlat 不符或格子无 wonder 位：', bad)
    ic = Counter(tuple(x['cell']) for x in w if x['icon'])
    print('  同格多个 icon：', [k for k, v in ic.items() if v > 1])
    wb = sum(1 for i in range(N) if cols['ft'][i] & fb['wonder'])
    print('  wonder 位格子数', wb, 'icon=true 奇观', sum(x['icon'] for x in w), '不同格', len({tuple(x['cell']) for x in w}))
    for x in random.Random(7).sample(w, 5):
        i = idx[tuple(x['cell'])]
        print(f'   抽 {x["id"]} {x["name"]} {x["type"]} rank={x["rank"]} lonlat={x["lonlat"]} -> 格 {x["cell"]} 省={D["prov"][cols["p"][i]] if cols["p"][i]>=0 else "海"} 地级={D["pref"][cols["f"][i]] if cols["f"][i]>=0 else None} approx={x["approx"]}')
    # 设施
    def chk(fn, bitname, filt=lambda r: True, k=5):
        rows = [r for r in csv.DictReader(open(os.path.join(C, 'facilities', fn), encoding='utf-8')) if filt(r) and r.get('lon')]
        miss = []
        for r in rows:
            q, rr = cell_of(float(r['lon']), float(r['lat']))
            i = idx.get((q, rr))
            if i is None or not (cols['ft'][i] & fb[bitname]): miss.append((r['name'], r['lon'], r['lat'], 'no cell' if i is None else D['prov'][cols['p'][i]] if cols['p'][i] >= 0 else 'sea'))
        print(f'  {fn}[{bitname}] 行 {len(rows)}，未落到带位格子 {len(miss)}：', miss[:8])
        for r in random.Random(3).sample(rows, min(k, len(rows))):
            q, rr = cell_of(float(r['lon']), float(r['lat'])); i = idx.get((q, rr))
            print(f'   抽 {r["name"]} ({r["lon"]},{r["lat"]}) -> 格 ({q},{rr}) 地级={D["pref"][cols["f"][i]] if i is not None and cols["f"][i]>=0 else None} csv城市={r.get("city_adcode")}')
    chk('airports.csv', 'airport')
    chk('power_plants.csv', 'nuclear', lambda r: r.get('is_nuclear') == 'True' and r.get('count_in_totals') == 'True', 3)
    chk('power_plants.csv', 'hydro_mega', lambda r: r.get('is_mega_hydro') == 'True' and r.get('count_in_totals') == 'True', 2)
    chk('ports.csv', 'port', lambda r: r.get('is_province_total') != 'True' and r.get('coord_is_placeholder') != 'True', 3)
    chk('rail_hubs.csv', 'rail_hub', k=2)

point_check()


# ---------- 3b. 河流是否越出国界、繁体 ----------
def river_check():
    from shapely.geometry import shape, Point, LineString
    from shapely.ops import unary_union
    from pyproj import Transformer
    inv = Transformer.from_crs(g['proj4'], 'EPSG:4326', always_xy=True)
    gj = json.load(open(os.path.join(C, 'geo', 'provinces.geojson'), encoding='utf-8'))
    land = unary_union([shape(f['geometry']) for f in gj['features']]).buffer(0.05)
    la = load('layers.json')
    out = defaultdict(float); tot = defaultdict(float)
    for rv in la['rivers']:
        pts = [inv.transform(x, y) for x, y in rv['coords']]
        ls = LineString(pts)
        tot[rv['name']] += ls.length
        out[rv['name']] += ls.difference(land).length
    print('\n== 3b. 河段越出国界（>2% 长度） ==')
    for k in sorted(tot, key=lambda k: -out[k] / tot[k]):
        if tot[k] and out[k] / tot[k] > 0.02: print(f'  {k or "(无名)"}: 境外 {out[k]/tot[k]*100:.1f}%')
    trad = set('東國門長爾龍灣廣陽陰條瀾滄紅黃沙漢灕遼嶺鴨綠圖們濟陽淮溝灘濱寧蘭鄉漁蘇杭灣澤')
    print('  繁体字命中', [r['name'] for r in la['rivers'] if set(r['name']) & trad])
    lk = la.get('lakes')
    print('  layers 是否含湖泊', 'lakes' in la)

river_check()
