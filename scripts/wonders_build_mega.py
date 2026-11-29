"""超级工程（只收有国务院/部委官方页面佐证、已建成的）-> mega_projects.csv（v2：出处换成中国政府网/水利部具体工程页面）
坐标：Nominatim/OSM 查询结果，线状/面状工程取 OSM 返回的代表点；全部 WGS84。
用法: python -I wonders_build_mega.py <geo_json> <taocha_village_json> <out_csv>"""
import sys, json, csv
geo = json.load(open(sys.argv[1], encoding='utf-8'))
tc = [x for x in json.load(open(sys.argv[2], encoding='utf-8')) if x.get('name') == '陶岔村'][0]
P = [
 dict(name='港珠澳大桥', type='跨海桥隧', provinces='广东省;香港特别行政区;澳门特别行政区', status='2018-10-23 开通',
      source_url='https://www.gov.cn/xinwen/2018-10/23/content_5333803.htm',
      source_url_2='',
      note='中国政府网（新华社）《习近平出席开通仪式并宣布港珠澳大桥正式开通》：总长约55公里', key='hzmb'),
 dict(name='三峡工程（三峡水利枢纽）', type='水利枢纽', provinces='湖北省', status='2020-11 完成整体竣工验收全部程序',
      source_url='https://www.gov.cn/yaowen/liebiao/202410/content_6979484.htm',
      source_url_2='http://sxs.mwr.gov.cn/sxyw/202209/t20220903_1285698.html',
      note='中国政府网（新华社）2024-10：“2020年11月1日，水利部、国家发展改革委公布，三峡工程日前完成整体竣工验收全部程序”，坝址在湖北省宜昌市三斗坪；水利部三峡工程管理司转载同一消息', key='sxdb'),
 dict(name='南水北调中线一期工程（陶岔渠首）', type='调水工程', provinces='河南省;湖北省;河北省;北京市;天津市', status='2014-12-12 正式通水',
      source_url='https://www.gov.cn/xinwen/2014-12/12/content_2790184.htm',
      source_url_2='http://www.mwr.gov.cn/xw/mtzs/qtmt/202605/t20260519_2111262.html',
      note='中国政府网（新华社）2014-12-12：中线一期工程正式通水，干线全长1432公里；水利部网站转载（北京日报 2026-05）：渠首位于河南省淅川县陶岔村', key='tcqs'),
]
rows = []
for p in P:
    key = p.pop('key'); g = geo.get(key)
    if g:
        lon, lat, est, cm = g[0], g[1], 'false', f'Nominatim/OSM：“{g[2]}”[{g[3]}]'
    else:
        lon, lat, est = round(float(tc['lon']), 5), round(float(tc['lat']), 5), 'false'
        cm = 'Nominatim/OSM：“陶岔村”[place/village]，水利部网站称渠首位于该村；为村点，距渠首闸约数公里内'
    rows.append(dict(name=p['name'], type=p['type'], provinces=p['provinces'], status=p['status'], lon=lon, lat=lat, crs='WGS84',
                     estimated=est, coord_method=cm, source_url=p['source_url'], source_url_2=p['source_url_2'], note=p['note']))
with open(sys.argv[3], 'w', newline='', encoding='utf-8') as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)
print('rows', len(rows))
