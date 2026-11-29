"""34 个省级单元覆盖表（含台湾省、香港、澳门），检查各奇观数据有没有漏单元。
用法: python -I wonders_province_coverage.py <clean_dir> <datav_all_json> <out_csv>"""
import sys, csv, json, os
D = sys.argv[1]
provs = [a for a in json.load(open(sys.argv[2], encoding='utf-8')) if a['level'] == 'province']
def rd(f): return list(csv.DictReader(open(os.path.join(D, f), encoding='utf-8')))
wh, a5, np_, cc, mp = rd('world_heritage.csv'), rd('scenic_5a.csv'), rd('national_parks.csv'), rd('city_clusters.csv'), rd('mega_projects.csv')
NOTE = {'台湾省': '暂无可用官方数据：UNESCO 名录无台湾省条目；5A、国家公园、国家级城市群规划均未覆盖台湾省（数据缺，非不存在）',
        '香港特别行政区': '5A/国家公园评定体系不覆盖；纳入粤港澳大湾区',
        '澳门特别行政区': '5A/国家公园评定体系不覆盖；世界遗产 1 项（澳门历史城区）；纳入粤港澳大湾区'}
out = []
for p in sorted(provs, key=lambda x: x['adcode']):
    n = p['name']
    out.append(dict(province=n, adcode=p['adcode'],
        world_heritage_any=sum(n in r['province'].split(';') for r in wh),
        world_heritage_primary=sum(r['province_primary'] == n for r in wh),
        scenic_5a_rated=sum(r['province'] == n and r['status'] == 'rated' for r in a5),
        scenic_5a_publicized_2026=sum(r['province'] == n and r['status'] == 'publicized_2026' for r in a5),
        national_parks_established=sum(r['status'] == 'established' and n in r['provinces'].split(';') for r in np_),
        national_park_candidates_listed=sum(r['status'] == 'candidate' and n in r['provinces'].split(';') for r in np_),
        city_clusters=';'.join(sorted({r['cluster_name'] for r in cc if r['member_province'] == n})),
        mega_projects=sum(n in r['provinces'].split(';') for r in mp),
        note=NOTE.get(n, '')))
with open(sys.argv[3], 'w', newline='', encoding='utf-8') as f:
    w = csv.DictWriter(f, fieldnames=list(out[0].keys())); w.writeheader(); w.writerows(out)
print('provinces', len(out))
