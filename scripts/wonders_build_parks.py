"""国家公园（正式设立 5 个）+ 官方点名的候选区 -> national_parks.csv
面积/设立日期/省份抄自 data/raw/wonders/national_parks_gov/ 下官方页面；
坐标无官方点位：取“代表性县级单元”DataV 中心点均值，estimated=true（方法见 coord_method）。
用法: python -I wonders_build_parks.py <datav_all_json> <out_csv>"""
import sys, json, csv
areas = json.load(open(sys.argv[1], encoding='utf-8'))
prov = {a['name']: a for a in areas if a['level'] == 'province'}
def kids(code): return [a for a in areas if a['parent'] == code]
def county(pv, name):
    p = prov[pv]['adcode']
    for a in kids(p) + [d for c in kids(p) for d in kids(c['adcode'])]:
        if a['name'] == name: return a
    raise KeyError((pv, name))
GOV101 = 'https://www.gov.cn/zhengce/zhengceku/2021-10/14/content_5642440.htm'
FOR_AREA = 'https://www.forestry.gov.cn/c/www/xwdt/13351.jhtml'
CAND1 = 'https://www.gov.cn/yaowen/liebiao/202308/content_6899058.htm'
CAND2 = 'https://www.forestry.gov.cn/c/www/zrgjgy/546265.jhtml'
CAND3 = 'https://www.forestry.gov.cn/c/www/zrgjgy/655751.jhtml'
CAND4 = 'https://www.forestry.gov.cn/c/www/zrgjgy/591093.jhtml'
EST = [  # name, provinces, area_km2, established, reps[(prov,county)], source_url, note
 ('三江源国家公园', '青海省;西藏自治区', 190700, '2021-10-12', [('青海省','治多县'),('青海省','曲麻莱县'),('青海省','杂多县'),('青海省','玛多县')], GOV101 + ' ; ' + FOR_AREA, '国函〔2021〕101号批复（2021-09-30），10-12 宣布设立；面积 19.07 万平方公里'),
 ('大熊猫国家公园', '四川省;陕西省;甘肃省', 22000, '2021-10-12', [('四川省','宝兴县'),('四川省','汶川县'),('四川省','平武县'),('陕西省','佛坪县'),('甘肃省','文县')], FOR_AREA, '官方口径“2.2 万平方公里”'),
 ('东北虎豹国家公园', '吉林省;黑龙江省', 14100, '2021-10-12', [('吉林省','珲春市'),('吉林省','汪清县'),('黑龙江省','东宁市')], FOR_AREA, '官方口径“1.41 万平方公里”；国新办发布会给出核心保护区 7585 + 一般控制区 6476 平方公里'),
 ('海南热带雨林国家公园', '海南省', 4269, '2021-10-12', [('海南省','五指山市'),('海南省','琼中黎族苗族自治县'),('海南省','白沙黎族自治县')], 'https://www.gov.cn/gongbao/content/2021/content_5647354.htm ; ' + FOR_AREA, '国函〔2021〕104号批复'),
 ('武夷山国家公园', '福建省;江西省', 1280, '2021-10-12', [('福建省','武夷山市'),('江西省','铅山县')], FOR_AREA, ''),
]
CAND = [  # name, provinces, reps, source, note
 ('黄河口国家公园候选区', '山东省', [('山东省','垦利区')], CAND1 + ' ; ' + CAND2, '官方点名“正在创建设立”'),
 ('钱江源—百山祖国家公园候选区', '浙江省', [('浙江省','开化县'),('浙江省','庆元县')], CAND1 + ' ; ' + CAND2, '原国家公园体制试点区'),
 ('卡拉麦里国家公园候选区', '新疆维吾尔自治区', [('新疆维吾尔自治区','富蕴县'),('新疆维吾尔自治区','奇台县')], CAND1 + ' ; ' + CAND2, ''),
 ('神农架国家公园候选区', '湖北省', [('湖北省','神农架林区')], CAND1, '原国家公园体制试点区'),
 ('辽河口国家公园候选区', '辽宁省', [('辽宁省','大洼区')], CAND1, ''),
 ('秦岭国家公园候选区', '陕西省', [('陕西省','周至县'),('陕西省','太白县')], CAND1 + ' ; ' + CAND4, ''),
 ('若尔盖国家公园候选区', '四川省', [('四川省','若尔盖县')], CAND1, '省份按候选区名称所在县确定（若跨省以官方方案为准）'),
 ('南山国家公园候选区', '湖南省', [('湖南省','城步苗族自治县')], CAND1, '原国家公园体制试点区'),
 ('祁连山国家公园候选区', '甘肃省;青海省', [('甘肃省','肃南裕固族自治县'),('青海省','祁连县')], CAND4, '官方文：地跨甘肃、青海两省；原体制试点区'),
 ('香格里拉国家公园候选区', '云南省', [('云南省','香格里拉市')], CAND4 + ' ; ' + CAND3, '原普达措体制试点区'),
 ('羌塘国家公园候选区', '西藏自治区', [('西藏自治区','尼玛县'),('西藏自治区','双湖县')], CAND2, ''),
 ('南岭国家公园候选区', '广东省', [('广东省','乳源瑶族自治县')], CAND2, '省份为估计（南岭跨粤湘桂），以官方方案为准'),
 ('亚洲象国家公园候选区', '云南省', [('云南省','勐腊县'),('云南省','景洪市')], CAND1 + ' ; ' + CAND2, ''),
 ('梵净山国家公园候选区', '贵州省', [('贵州省','江口县'),('贵州省','印江土家族苗族自治县')], CAND1, '官方文：位于贵州省境内'),
 ('西南岩溶国家公园候选区', '广西壮族自治区;贵州省', [('贵州省','荔波县'),('广西壮族自治区','环江毛南族自治县')], CAND3, '官方页面中人大代表表述“广西正积极与贵州协同创建”'),
]
import math
A_, EE_ = 6378245.0, 0.00669342162296594323
def _wgs2gcj(lon, lat):
    x, y = lon - 105, lat - 35
    dlat = -100 + 2*x + 3*y + 0.2*y*y + 0.1*x*y + 0.2*math.sqrt(abs(x)) + (20*math.sin(6*x*math.pi) + 20*math.sin(2*x*math.pi))*2/3 \
        + (20*math.sin(y*math.pi) + 40*math.sin(y/3*math.pi))*2/3 + (160*math.sin(y/12*math.pi) + 320*math.sin(y*math.pi/30))*2/3
    dlon = 300 + x + 2*y + 0.1*x*x + 0.1*x*y + 0.1*math.sqrt(abs(x)) + (20*math.sin(6*x*math.pi) + 20*math.sin(2*x*math.pi))*2/3 \
        + (20*math.sin(x*math.pi) + 40*math.sin(x/3*math.pi))*2/3 + (150*math.sin(x/12*math.pi) + 300*math.sin(x/30*math.pi))*2/3
    rl = lat/180*math.pi; m = 1 - EE_*math.sin(rl)**2; sm = math.sqrt(m)
    return lon + dlon*180/(A_/sm*math.cos(rl)*math.pi), lat + dlat*180/((A_*(1-EE_))/(m*sm)*math.pi)
def gcj2wgs(lon, lat):
    x, y = lon, lat
    for _ in range(5):
        gx, gy = _wgs2gcj(x, y); x, y = x - (gx - lon), y - (gy - lat)
    return round(x, 4), round(y, 4)
cols = ['name','status','provinces','area_km2','established','lon','lat','crs','estimated','coord_method','source_url','note']
rows = []
def pt(reps):
    pts = [county(p, c) for p, c in reps]
    lon, lat = gcj2wgs(sum(a['lng'] for a in pts) / len(pts), sum(a['lat'] for a in pts) / len(pts))
    return lon, lat, '代表性县级单元中心点均值（DataV/高德区划中心 GCJ-02 转 WGS84）：' + '、'.join(c for _, c in reps)
for n, pv, ar, est, reps, src, note in EST:
    lon, lat, m = pt(reps)
    rows.append(dict(name=n, status='established', provinces=pv, area_km2=ar, established=est, lon=lon, lat=lat, crs='WGS84', estimated='true', coord_method=m, source_url=src, note=note))
for n, pv, reps, src, note in CAND:
    lon, lat, m = pt(reps)
    rows.append(dict(name=n, status='candidate', provinces=pv, area_km2='', established='', lon=lon, lat=lat, crs='WGS84', estimated='true', coord_method=m, source_url=src, note=note))
with open(sys.argv[2], 'w', newline='', encoding='utf-8') as f:
    w = csv.DictWriter(f, fieldnames=cols); w.writeheader(); w.writerows(rows)
print('rows', len(rows))
