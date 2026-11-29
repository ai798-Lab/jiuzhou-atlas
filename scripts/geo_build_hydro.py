"""Clip Natural Earth 10m rivers_lake_centerlines / lakes to the national outline (DataV), write rivers.geojson & lakes.geojson.
Applies a Chinese-name correction table (domestic naming) keyed by Natural Earth ne_id, and converts any remaining
traditional characters to simplified (OpenCC t2s).
Usage: python -I geo_build_hydro.py <ne_physical_dir> <border_geojson> <clean_out_dir>"""
import sys, os, json, shapefile
from shapely.geometry import shape, mapping
from shapely.prepared import prep
from opencc import OpenCC
T2S = OpenCC("t2s").convert
ne, border, out = sys.argv[1:4]
B = [f for f in json.load(open(border, encoding="utf-8"))["features"] if f["properties"]["kind"] == "outline_polygon"][0]
china = shape(B["geometry"]).buffer(0.02); pc = prep(china)
KEEP = ["name", "name_zh", "name_en", "featurecla", "scalerank", "min_zoom", "ne_id", "wikidataid"]

# ---- name corrections (ne_id -> (name_zh, status, note)) ----
# status: corrected = NE 中文名错误或用了境外河名，按国内通行名改正；
#         named_from_course = NE 无名，按河段起止点与流经地判定国内通行名；
#         simplified = 仅繁转简（自动处理，不在表里）。
R = "corrected"; C = "named_from_course"
RIVER_FIX = {
    1159119517: ("澜沧江", R, "NE 标为湄公河；该段 96.9~101.2E 全在国内，国内称澜沧江"),
    1159121213: ("雅鲁藏布江", R, "NE 标为布拉马普特拉河（Dihang）；该段位于藏南，国内称雅鲁藏布江"),
    1159126861: ("海拉尔河", R, "NE name=Hailar 但 name_zh 误为额尔古纳河；河段经海拉尔市、在阿巴该图附近汇入额尔古纳河"),
    1159122839: ("狮泉河（森格藏布）", R, "NE 标为印度河（Indus）；国内段称狮泉河/森格藏布"),
    1159120735: ("孔雀河（马甲藏布）", R, "NE 标为加格拉河（Ghaghara）；国内段称孔雀河/马甲藏布（普兰县），与新疆孔雀河同名不同河"),
    1159120977: ("朋曲", R, "NE 标为萨普特河（Sapt Kosi）；国内段称朋曲"),
    1159128813: ("察隅河", R, "NE 标为卢希特河（Lohit）；该段位于藏南，国内称察隅河"),
    1159128355: ("当曲", R, "NE name=Dam、name_zh 误译为水库；河段自唐古拉山东段北流，在囊极巴陇（约 92.9E、34.1N）与沱沱河汇合，为长江南源当曲"),
    1159110599: ("沭河", R, "NE 标为伊河（Yi）；河段源出沂山、经莒县（距 0.03°）南流，不经临沂城（距 0.17°），走向与沭河一致；伊河在河南"),
    1159110743: ("马莲河（环江）", R, "NE 标为洹河；该段 107.2~107.9E 自定边、环县南流经庆阳入泾河，为环江-马莲河；洹河在河南安阳"),
    1159126657: ("李仙江", R, "NE 标为沱江（越南沱江 Song Da 的中文名）；国内段称李仙江（上游把边江）"),
    1159111441: ("沙颍河", R, "NE 标为泉河；河段源出鲁山尧山，经漯河、周口至界首，为沙河-沙颍河"),
    1159119875: ("淮河", R, "NE name=Hudi（胡迪河）；三段分别为正阳关至洪泽湖淮河干流、洪泽湖湖心线、入江水道，属淮河下游"),
    1159128701: ("融江", R, "NE 标为榕江；河段经融安、融水，为柳江上游融江；榕江为贵州县名/广东另一条河"),
    1159129177: ("丹江", R, "NE 标为丹河；该段穿丹江口水库，为汉江支流丹江"),
    1159129185: ("丹江", R, "NE 标为丹河；陕西商洛至河南淅川段为丹江"),
    1159128341: ("大理河", R, "NE 标为大里溪；陕北靖边至绥德段为无定河支流大理河"),
    1159110613: ("波仓藏布", R, "NE 标为博格卡河（Bogcang）；国内通行名波仓藏布"),
    1159124255: ("第二松花江", R, "NE name=Di'er Songhua，name_zh 简写为松花江；补全为第二松花江"),
    1159124271: ("第二松花江", R, "同上"),
    1159128931: ("第二松花江", R, "同上"),
    1159112125: ("独龙江", R, "NE 标为独龙江－恩梅江；国内段称独龙江"),
    1159128029: ("二道松花江", R, "NE 标为二道河；长白山北坡至两江口段为二道松花江"),
    1159121303: ("娘江曲", R, "NE 标为玛纳斯河（不丹 Manas，与新疆玛纳斯河重名）；该段在错那市南流入不丹，为娘江曲（Nyamjang Chu）"),
    1159111209: ("西巴霞曲", C, "NE 无名；源出隆子县、东流后南折入藏南，终点约 94.3E、27.5N，走向与西巴霞曲（Subansiri 上游）一致"),
    1159110703: ("措勤藏布", C, "NE 无名；自南向北流入扎日南木错（约 85.6E、30.9N），走向与措勤藏布一致"),
    1159122359: ("噶尔藏布", C, "NE 无名；自门士一带西北流，约 79.7E、32.5N 汇入狮泉河，走向与噶尔藏布一致"),
    1159128867: ("裕溪河", C, "NE 无名；自巢湖东口东流至裕溪口入长江，走向与裕溪河一致"),
    1159123017: ("吴淞江", C, "NE 无名；自太湖瓜泾口东流经苏州至上海吴淞口，走向与吴淞江（下游称苏州河）一致"),
}
# Foreign rivers that only enter the clip as border-buffer slivers (<10 km): dropped
RIVER_DROP = {
    1159122643: "恒河 5.6km 碎段（象泉河上游附近的裁剪残段，非国内河名）",
    1159128087: "比金河 3.7km（俄罗斯境内河流，边界外扩 0.02° 带入的碎段）",
    1159119353: "结雅河 6.6km（俄罗斯境内河流，边界碎段）",
    1159122913: "石勒喀河 3.4km（俄罗斯境内河流，额尔古纳河口边界碎段）",
}
LAKE_FIX = {
    1159114699: ("泊湖", R, "NE name=Po Hu，name_zh 误为鄱湖（易与鄱阳湖混淆）；该湖位于安徽宿松、望江（116.3~116.6E、30.1~30.3N），为泊湖"),
    1159115267: ("扎日南木错", C, "NE 无名；位置约 85.3~85.9E、30.7~31.1N，面积约 1009km²，与扎日南木错位置与面积一致"),
    1159126073: ("水丰水库", R, "NE 标为苏邦水库（Sup'ung 音译）；鸭绿江上中朝界河水库，国内称水丰水库"),
}
LAKE_DROP = {}

def run(layer, outname, kind, FIX, DROP):
    r = shapefile.Reader(os.path.join(ne, layer), encoding="utf-8")
    flds = [f[0] for f in r.fields][1:]; feats = []; dropped = []
    for sr in r.iterShapeRecords():
        g = shape(sr.shape.__geo_interface__)
        if g.is_empty or not pc.intersects(g): continue
        if kind == "poly" and not g.is_valid: g = g.buffer(0)
        clipped = g.intersection(china)
        if clipped.is_empty: continue
        rec = dict(zip(flds, sr.record))
        p = {k: rec.get(k) for k in KEEP if k in rec}
        nid = p.get("ne_id")
        if nid in DROP: dropped.append(nid); continue
        orig = p.get("name_zh") or ""
        p["name_zh_ne"] = orig
        if nid in FIX:
            p["name_zh"], p["name_zh_status"], p["name_note"] = FIX[nid]
        elif orig:
            s = T2S(orig)
            p["name_zh"] = s
            p["name_zh_status"] = "simplified" if s != orig else "ne"
            p["name_note"] = "NE 繁体名转简体" if s != orig else ""
        else:
            p["name_zh"] = None; p["name_zh_status"] = "unnamed"; p["name_note"] = "Natural Earth 无名称，未能可靠判定，地图上不标注"
        p["clipped"] = not g.within(china)
        p["length_km_approx" if kind == "line" else "area_km2_approx"] = None
        feats.append({"type": "Feature", "properties": p, "geometry": mapping(clipped)})
    missing = (set(FIX) | set(DROP)) - {f["properties"]["ne_id"] for f in feats} - set(dropped)
    assert not missing, f"correction table ids not found: {missing}"
    from pyproj import Transformer
    from shapely.ops import transform
    tf = Transformer.from_crs("EPSG:4326", "+proj=aea +lat_1=25 +lat_2=47 +lon_0=105 +datum=WGS84", always_xy=True).transform
    for f in feats:
        gg = transform(tf, shape(f["geometry"]))
        if kind == "line": f["properties"]["length_km_approx"] = round(gg.length / 1000, 1)
        else: f["properties"]["area_km2_approx"] = round(gg.area / 1e6, 1)
    # self-checks: no traditional characters, no leftover foreign/odd names
    BAD = ["湄公河", "布拉马普特拉", "印度河", "恒河", "加格拉", "萨普特", "卢希特", "水库" if kind == "line" else "@@", "鄱湖", "苏邦"]
    for f in feats:
        n = f["properties"]["name_zh"] or ""
        assert T2S(n) == n, n
        assert not any(b in n for b in BAD), n
    json.dump({"type": "FeatureCollection", "features": feats}, open(os.path.join(out, outname), "w", encoding="utf-8"),
              ensure_ascii=False, separators=(",", ":"))
    st = {}
    for f in feats: st[f["properties"]["name_zh_status"]] = st.get(f["properties"]["name_zh_status"], 0) + 1
    print(outname, len(feats), "dropped", len(dropped), st, os.path.getsize(os.path.join(out, outname)))
run("ne_10m_rivers_lake_centerlines", "rivers.geojson", "line", RIVER_FIX, RIVER_DROP)
run("ne_10m_lakes", "lakes.geojson", "poly", LAKE_FIX, LAKE_DROP)
