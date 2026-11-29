"""Build provinces / prefectures / nanhai / border GeoJSON from DataV GeoAtlas areas_v3 downloads.
Usage: python -I geo_build_boundaries.py <datav_raw_dir> <clean_out_dir>"""
import sys, os, json
from shapely.geometry import shape, mapping, MultiPolygon, Polygon
from shapely.validation import make_valid
src, out = sys.argv[1], sys.argv[2]; os.makedirs(out, exist_ok=True)
L = lambda n: json.load(open(os.path.join(src, n), encoding="utf-8"))
MUNI = {110000, 120000, 310000, 500000}; SAR = {810000, 820000}; TW = 710000
SRC = "DataV.GeoAtlas areas_v3 (data from AMap/高德开放平台), coordinates as served (GCJ-02 per DataV docs, not converted)"

def polys(g):
    g = make_valid(g)
    if g.geom_type == "Polygon": return MultiPolygon([g])
    if g.geom_type == "MultiPolygon": return g
    ps = []
    for p in getattr(g, "geoms", []):
        if p.geom_type == "Polygon": ps.append(p)
        elif p.geom_type == "MultiPolygon": ps.extend(p.geoms)
    return MultiPolygon(ps)

def fc(feats): return {"type": "FeatureCollection", "features": feats}
def dump(name, obj):
    p = os.path.join(out, name)
    json.dump(obj, open(p, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    print(name, len(obj["features"]), os.path.getsize(p))

nat = L("100000_full.json")
prov, pref, jd = [], [], None
for f in nat["features"]:
    pr = f["properties"]; ad = pr.get("adcode")
    if ad == "100000_JD": jd = f; continue
    g = polys(shape(f["geometry"]))
    name = pr["name"]
    prov.append({"type": "Feature", "properties": {"adcode": str(ad), "name": name, "level": "province",
                 "province_type": "municipality" if ad in MUNI else "sar" if ad in SAR else "province",
                 "center": pr.get("center"), "source": SRC}, "geometry": mapping(g)})
    whole = ad in MUNI or ad in SAR or ad == TW
    if whole:
        pref.append({"type": "Feature", "properties": {"adcode": str(ad), "name": name, "province_adcode": str(ad),
                     "unit_type": {True: "municipality_whole"}.get(ad in MUNI) or ("sar_whole" if ad in SAR else "taiwan_whole"),
                     "datav_level": "province", "source": SRC}, "geometry": mapping(g)})
        continue
    for c in L(f"{ad}_full.json")["features"]:
        cp = c["properties"]; cad = str(cp["adcode"])
        ut = "county_level_direct" if cad[2:4] == "90" else "prefecture"
        pref.append({"type": "Feature", "properties": {"adcode": cad, "name": cp["name"], "province_adcode": str(ad),
                     "unit_type": ut, "datav_level": cp.get("level"), "source": SRC},
                     "geometry": mapping(polys(shape(c["geometry"])))})
dump("provinces.geojson", fc(prov)); dump("prefectures.geojson", fc(pref))

# Nanhai: ten-dash line (DataV 100000_JD, stored as thin polygons) + South China Sea island polygons
ns = [{"type": "Feature", "properties": {"kind": "dash_line", "name": "南海断续线（十段线）", "source": SRC + " feature adcode=100000_JD"},
       "geometry": jd["geometry"]}]
groups = {}
for f in nat["features"]:
    if f["properties"].get("adcode") not in (440000, 460000): continue
    for p in polys(shape(f["geometry"])).geoms:
        c = p.centroid
        if c.y < 17.5 or (c.x > 115 and c.y < 21.5):
            grp = ("东沙群岛" if c.y > 19 else "西沙群岛" if c.y > 15.5 else "中沙群岛（含黄岩岛）" if c.y > 13.5 and c.x > 113 else "南沙群岛" if c.y < 12.5 else "西沙/中沙群岛")
            groups.setdefault((f["properties"]["adcode"], grp), []).append(p)
for (ad, grp), ps in sorted(groups.items()):
    ns.append({"type": "Feature", "properties": {"kind": "islands", "name": grp, "province_adcode": str(ad), "n_polygons": len(ps),
               "source": SRC + "; island parts selected by centroid (lat<17.5, or lon>115 & lat<21.5)",
               "grouping_method": "按质心经纬度规则自动分组（东沙 lat>19；西沙 15.5<lat<=19；中沙 13.5<lat<=15.5 且 lon>113；南沙 lat<12.5），非官方逐岛名录",
               "manual_review": ("组内质心约 115.40E、13.95N 的小面按规则归入中沙组，位置接近中南暗沙，是否属中沙群岛需人工按民政部标准地名核对" if grp.startswith("中沙") else "")},
               "geometry": mapping(MultiPolygon(ps))})
dump("nanhai.geojson", fc(ns))

o = L("100000.json")["features"][0]
g = polys(shape(o["geometry"]))
dump("border.geojson", fc([
    {"type": "Feature", "properties": {"kind": "outline_polygon", "name": "中华人民共和国", "adcode": "100000", "source": SRC + " 100000.json",
     "note": "全国外轮廓面（含陆地边界与海岸线，DataV 未单独区分陆地国界与海岸线）"}, "geometry": mapping(g)},
    {"type": "Feature", "properties": {"kind": "outline_line", "name": "全国外轮廓线", "source": SRC + " 100000.json",
     "note": "由外轮廓面取边界得到，含海岸线"}, "geometry": mapping(g.boundary)},
]))
