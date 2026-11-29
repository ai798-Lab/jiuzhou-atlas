"""生成 5A 景区 Nominatim 查询词（去掉市县前缀与通用后缀），输出紧凑 JSON 给浏览器面板跑。
用法: python -I wonders_5a_queries.py <5a_list_csv> <datav_all_json> <out_json>"""
import sys, csv, json, re
rows = list(csv.DictReader(open(sys.argv[1], encoding='utf-8')))
areas = {a['adcode']: a for a in json.load(open(sys.argv[2], encoding='utf-8'))}
SUF = ['文化生态旅游区','生态旅游区','文化旅游景区','文化旅游区','历史文化旅游区','文化景区','旅游风景区','风景名胜区','风景旅游区','旅游景区','旅游区','风景区','景区','游览区','旅游度假区','景点']
ADMIN_SHORT = re.compile(r'^(.{2,4}?州)')
def strip_admin(n, r):
    changed = True
    while changed:
        changed = False
        for k in ('city', 'district'):
            v = r[k]
            if v and n.startswith(v) and len(n) > len(v) + 1:
                n = n[len(v):]; changed = True
        m = re.match(r'^(湘西州|恩施州|黔西南州|黔东南州|阿坝州|甘孜州|海西州|海北州|甘南州|临夏州|延边州|文山州|迪庆州|大理州|西双版纳州|红河州|楚雄州|兵团)', n)
        if m and len(n) > len(m.group(1)) + 1: n = n[len(m.group(1)):]; changed = True
        m = re.match(r'^(.{1,4}?(县|市))(?=.{2,})', n)
        if m and r['district'] and m.group(1) == r['district']: n = n[len(m.group(1)):]; changed = True
    return n
def core(r):
    n = re.sub(r'[（(].*?[)）]', '', r['name_core'])
    n = strip_admin(n, r)
    full = n
    n2 = n
    for s in SUF:
        if n2.endswith(s) and len(n2) > len(s) + 1: n2 = n2[:-len(s)]; break
    n2 = re.split('[·•—－-]', n2)[0].strip()
    return n2, full
out = []
for i, r in enumerate(rows):
    c = areas[int(r['district_adcode'] or r['city_adcode'])]
    cc = areas[int(r['city_adcode'])]
    q1, q2 = core(r)
    out.append([i, q1, q2 if q2 != q1 else '', round(cc['lng'], 3), round(cc['lat'], 3)])
json.dump(out, open(sys.argv[3], 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
print(len(out)); print(json.dumps(out[:15], ensure_ascii=False))
