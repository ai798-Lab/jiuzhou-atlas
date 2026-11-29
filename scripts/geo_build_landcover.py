"""Mosaic point-sampled GLAD GLCLU 2020 tiles -> landcover.tif (9-class) + landcover_glad_raw.tif + landcover_legend.json.
Grid: 0.01 deg, lon 73-136, lat 3-54, EPSG:4326.  Usage: python -I geo_build_landcover.py <sampled_dir> <clean_out_dir>"""
import sys, os, glob, json, numpy as np, rasterio
from rasterio.transform import from_origin
src, out = sys.argv[1], sys.argv[2]
RES = 0.01; W0, E0, S0, N0 = 73.0, 136.0, 3.0, 54.0
w, h = round((E0 - W0) / RES), round((N0 - S0) / RES)
raw = np.full((h, w), 255, np.uint8)
tiles = sorted(glob.glob(os.path.join(src, "*_s40.tif")))
for t in tiles:
    with rasterio.open(t) as s:
        a = s.read(1); tr = s.transform
        assert abs(tr.a - RES) < 1e-9
        c0 = round((tr.c - W0) / RES); r0 = round((N0 - tr.f) / RES)
        rs, re_ = max(r0, 0), min(r0 + a.shape[0], h); cs, ce = max(c0, 0), min(c0 + a.shape[1], w)
        if rs < re_ and cs < ce:
            raw[rs:re_, cs:ce] = a[rs - r0:re_ - r0, cs - c0:ce - c0]
CLASSES = [
    (0, "海洋", "ocean", [254]),
    (1, "耕地", "cropland", [244]),
    (2, "森林", "forest", list(range(25, 49))),
    (3, "草地（含灌丛）", "grassland_incl_shrub", list(range(4, 25))),
    (4, "灌丛", "shrubland", []),
    (5, "荒漠裸地", "desert_bare", [0, 1, 2, 3]),
    (6, "冰雪", "snow_ice", [241]),
    (7, "水体", "water", list(range(200, 208))),
    (8, "湿地", "wetland", list(range(100, 149))),
    (9, "城镇", "built_up", [250]),
]
lut = np.full(256, 255, np.uint8)
for code, _, _, src_vals in CLASSES:
    for v in src_vals: lut[v] = code
# GLAD publishes no tile for all-ocean 20N_130E (10-20N, 130-140E); that block is open Pacific -> mark ocean
r_a, r_b = round((N0 - 20) / RES), round((N0 - 10) / RES); c_a = round((130 - W0) / RES)
if not os.path.exists(os.path.join(src, "20N_130E_s40.tif")): raw[r_a:r_b, c_a:] = 254
lc = lut[raw]
prof = dict(driver="GTiff", dtype="uint8", width=w, height=h, count=1, crs="EPSG:4326", transform=from_origin(W0, N0, RES, RES),
            nodata=255, compress="deflate", tiled=True, blockxsize=256, blockysize=256)
with rasterio.open(os.path.join(out, "landcover.tif"), "w", **prof) as d:
    d.write(lc, 1); d.update_tags(source="GLAD GLCLU 2000-2020 v2, year 2020", sampling="nearest point sample every 40th 30m pixel (0.01 deg)")
with rasterio.open(os.path.join(out, "landcover_glad_raw.tif"), "w", **prof) as d:
    d.write(raw, 1); d.update_tags(source="GLAD GLCLU 2000-2020 v2, year 2020, original GLAD map values", sampling="nearest point sample every 40th 30m pixel")
u, n = np.unique(lc, return_counts=True); tot = n.sum()
legend = {
    "raster": "landcover.tif", "nodata": 255, "crs": "EPSG:4326", "resolution_deg": RES, "bounds": [W0, S0, E0, N0],
    "source": "Potapov et al. 2022, GLAD Global Land Cover and Land Use Change 2000-2020 (v2), 2020 map, 30 m; https://glad.umd.edu/dataset/GLCLU2000-2020 ; files read from https://storage.googleapis.com/earthenginepartners-hansen/GLCLU2000-2020/v2/2020/",
    "method": "每个 10°×10° 原始瓦片按每 40 行、每 40 列取 1 个 30m 像元（最近邻点采样，取样点位于 0.01° 格子中心附近），不做众数聚合；再按下表把 GLAD 原始值映射为 9 类。原始 GLAD 值另存 landcover_glad_raw.tif。",
    "estimated": False,
    "caveats": [
        "灌丛（code 4）：GLAD 把 <3m 的草本与灌木统一记为 short vegetation，无法区分草地与灌丛，故灌丛类为空，灌丛并入 code 3。",
        "荒漠裸地/草地分界为本项目自定阈值：GLAD 值 0-3（短植被覆盖 ≤15%）记荒漠裸地，4-24（≥19%）记草地。",
        "GLAD 湿地类（100-148，含湿地上的树木/短植被/盐沼）全部记湿地。",
        "海洋 254 记 code 0；GLAD 无数据记 255。nodata=255 约占全幅 25%，几乎全在远海（GLAD 只在近岸标 254，远海不发布像元），国内陆域内 255 占比约 0.06%。前端渲染时请把 255 当作海洋画，不要显示成“缺数据”。",
        "城镇（code 9）沿用 GLAD 建成区定义（built-up，含农村居民点和道路等不透水面），国内陆域占比约 6.0%，口径大于官方“城市建设用地/城区面积”统计。展示时须注明口径为遥感建成区，不可当作官方建设用地统计引用。",
        "GLAD 未发布全海洋瓦片 20N_130E（10-20N、130-140E，西太平洋开阔洋面），该块直接记为海洋 code 0。",
        "点采样会有椒盐噪声；对 25km 六边形求面积占比时统计误差很小。",
    ],
    "classes": [{"code": c, "name_zh": zh, "name_en": en, "glad_values": vs, "pixel_share_in_bbox": round(float(n[u == c].sum()) / tot, 5)} for c, zh, en, vs in CLASSES],
}
json.dump(legend, open(os.path.join(out, "landcover_legend.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print(len(tiles), "tiles;", dict(zip(u.tolist(), n.tolist())))
