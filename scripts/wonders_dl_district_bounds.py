"""下载 5A 景区所属地级单元的区县边界（DataV areas_v3 {adcode}_full.json）。
用法: python -I wonders_dl_district_bounds.py <scenic_5a_csv> <prefectures_geojson> <out_dir>
县级直管单元（无下级区县）跳过；直辖市下载其区县全集。"""
import sys, csv, json, os, time, requests
rows = list(csv.DictReader(open(sys.argv[1], encoding='utf-8')))
units = {f['properties']['adcode']: f['properties']['unit_type'] for f in json.load(open(sys.argv[2], encoding='utf-8'))['features']}
need = sorted(set(r['city_adcode'] for r in rows))
s = requests.Session(); s.headers['User-Agent'] = 'china-civ-research'
ok = skip = fail = 0
for a in need:
    if units.get(a) == 'county_level_direct': skip += 1; continue
    p = os.path.join(sys.argv[3], f'{a}_full.json')
    if os.path.exists(p) and os.path.getsize(p) > 1000: ok += 1; continue
    r = s.get(f'https://geo.datav.aliyun.com/areas_v3/bound/{a}_full.json', timeout=30)
    if r.status_code == 200 and r.content[:1] == b'{':
        open(p, 'wb').write(r.content); ok += 1
    else:
        fail += 1; print('FAIL', a, r.status_code)
    time.sleep(0.3)
print('ok', ok, 'skip', skip, 'fail', fail)
