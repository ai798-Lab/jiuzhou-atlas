"""5A 复查轮：对未通过严格校验的景区，用 Nominatim（limit=10，viewbox=所属地级单元外包框，bounded=1）重查。
用法: python -I wonders_5a_requery.py <plan_json> <prefectures_geojson> <out_json>
plan_json: [[idx, city_adcode, [query,...]], ...]；已有 out_json 时增量续跑（同 idx+query 不重复查）。
限速 1.1 秒/次，User-Agent: china-civ-research。"""
import sys, json, time, os, requests
from shapely.geometry import shape
plan = json.load(open(sys.argv[1], encoding='utf-8'))
bbox = {f['properties']['adcode']: shape(f['geometry']).bounds for f in json.load(open(sys.argv[2], encoding='utf-8'))['features']}
out = json.load(open(sys.argv[3], encoding='utf-8')) if os.path.exists(sys.argv[3]) else {}
s = requests.Session(); s.headers['User-Agent'] = 'china-civ-research'
n = 0; fails = 0
# 之前网络失败被记成空结果的块，重新查
for k in list(out): out[k] = [b for b in out[k] if b['results']] or out.pop(k) and []
out = {k: v for k, v in out.items() if v}
for idx, city, queries in plan:
    done = {b['query'] for b in out.get(str(idx), [])}
    if fails >= 8: print('too many failures, stop', flush=True); break
    for q in queries:
        if q in done: continue
        x0, y0, x1, y1 = bbox[city]
        params = dict(q=q, format='jsonv2', limit=10, countrycodes='cn', bounded=1, viewbox=f'{x0-0.1},{y1+0.1},{x1+0.1},{y0-0.1}', **{'accept-language': 'zh'})
        for t in range(3):
            try:
                r = s.get('https://nominatim.openstreetmap.org/search', params=params, timeout=30); r.raise_for_status(); res = r.json(); break
            except Exception as e:
                res = None; time.sleep(5)
        if res is None:
            fails += 1; print('FAIL', idx, q, flush=True)
            if fails >= 8: break
            continue
        fails = 0
        out.setdefault(str(idx), []).append({'query': q, 'results': [
            {'lon': float(x['lon']), 'lat': float(x['lat']), 'category': x['category'], 'type': x['type'], 'name': x.get('name') or '',
             'display_name': x.get('display_name', '')} for x in res]})
        n += 1
        if n % 20 == 0:
            json.dump(out, open(sys.argv[3], 'w', encoding='utf-8'), ensure_ascii=False); print(n, flush=True)
        time.sleep(1.1)
json.dump(out, open(sys.argv[3], 'w', encoding='utf-8'), ensure_ascii=False, indent=0)
print('queries sent', n, 'rows', len(out))
