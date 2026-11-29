"""网格几何：六边形铺设、陆地判定、省/地级归属、高程与地表覆盖聚合、地形分类、河流。"""
import json
import time

import numpy as np
import rasterio
import shapely
from shapely.geometry import shape

from grid_common import (
    CELL_AREA, GEO, HEX_KM, HEX_NEIGHBORS, INV, SQ3, axial_xy, hex_polygons, load_geojson, project_geom, xy_axial,
)

LAND_MIN_FRAC = 0.12      # 格子内陆地面积占比 ≥12% 记为陆地格
ISLAND_MIN_KM2 = 1.0      # 面积 ≥1 平方公里的岛屿：所在格不足 12% 也保留为陆地格（岛礁格）
NANHAI_LAT = 21.0         # 纬度低于 21°N 的岛礁不论大小都保留（南海诸岛）
SEA_RINGS = 2             # 陆地外近海圈数：第 1 圈 coast，第 2 圈 water

# 地表覆盖代码（landcover_legend.json）-> 前端 land 键
LC_KEYS = {1: "cropland", 2: "forest", 3: "grassland", 4: "shrub", 5: "bare", 6: "snow", 7: "water", 8: "wetland", 9: "urban"}
LC_ORDER = ["cropland", "forest", "grassland", "shrub", "bare", "snow", "water", "wetland", "urban"]

# 地形分类阈值（写进 lenses.json 的说明）
TERRAIN_RULES = [
    ("water", "水体像元 ≥50%（湖泊、水库）"),
    ("snow", "冰雪像元 ≥40%"),
    ("urban", "遥感建成区像元 ≥35%"),
    ("desert", "荒漠裸地像元 ≥50%"),
    ("mountains", "平均海拔 ≥3000 米且起伏 ≥350 米，或起伏 ≥250 米"),
    ("plateau", "平均海拔 ≥3000 米且起伏 <350 米"),
    ("hills", "起伏 100~250 米"),
    ("forest", "林地像元 ≥50%"),
    ("wetland", "湿地像元 ≥30%"),
    ("grassland", "草地（含灌丛）像元 ≥50%"),
    ("plains", "以上都不满足（多为耕地与混合覆盖的低起伏区）"),
    ("island", "陆地不足格子面积 12% 但含岛屿的格子（岛礁格）"),
]
RELIEF_NOTE = "起伏 = 格内 1/60° 高程像元（SRTM 90m 先平均到约 1.85km）的标准差"


def log(*a):
    print(time.strftime("%H:%M:%S"), *a, flush=True)


def load_units():
    """地级单元（370 个）投影到公里坐标。"""
    g = load_geojson(GEO / "prefectures.geojson")
    units = []
    for f in g["features"]:
        p = f["properties"]
        geom = shape(f["geometry"])
        if not geom.is_valid:
            geom = shapely.make_valid(geom)
        pg = project_geom(geom)
        if not pg.is_valid:
            pg = shapely.make_valid(pg)
        units.append({
            "adcode": str(p["adcode"]), "name": p["name"], "prov": str(p["province_adcode"]),
            "unit_type": p.get("unit_type"), "geom_ll": geom, "geom": pg, "area_km2": pg.area,
        })
    return units


def build_cells(units):
    t0 = time.time()
    geoms = np.array([u["geom"] for u in units], dtype=object)
    allb = shapely.union_all(geoms).bounds
    pad = HEX_KM * (SEA_RINGS + 2)
    minx, miny, maxx, maxy = allb[0] - pad, allb[1] - pad, allb[2] + pad, allb[3] + pad
    dy = HEX_KM * SQ3 / 2
    qs, rs = [], []
    for r in range(int(np.floor(miny / dy)) - 1, int(np.ceil(maxy / dy)) + 2):
        q0 = int(np.floor(minx / HEX_KM - r / 2)) - 1
        q1 = int(np.ceil(maxx / HEX_KM - r / 2)) + 1
        qs.extend(range(q0, q1 + 1))
        rs.extend([r] * (q1 - q0 + 1))
    cq = np.array(qs, dtype=np.int64)
    cr = np.array(rs, dtype=np.int64)
    cx, cy = axial_xy(cq, cr)
    hexes = hex_polygons(cx, cy)
    log(f"候选格 {len(cq)}")

    tree = shapely.STRtree(geoms)
    hi, ui = tree.query(hexes, predicate="intersects")
    log(f"相交对 {len(hi)}")
    # 完全落在单元内部的格子直接取整格面积，只对边界格求交
    wi_h, wi_u = tree.query(hexes, predicate="within")
    inside = set(zip(wi_h.tolist(), wi_u.tolist()))
    is_in = np.array([(a, b) in inside for a, b in zip(hi.tolist(), ui.tolist())], dtype=bool)
    area = np.full(len(hi), CELL_AREA)
    todo = ~is_in
    area[todo] = shapely.area(shapely.intersection(hexes[hi[todo]], geoms[ui[todo]]))
    log(f"相交面积计算完成（边界对 {int(todo.sum())}），{time.time() - t0:.1f}s")
    keep = area > 1e-6
    hi, ui, area = hi[keep], ui[keep], area[keep]

    ncand = len(cq)
    land_area = np.bincount(hi, weights=area, minlength=ncand)
    # 每格面积最大的单元
    order = np.lexsort((-area, hi))
    first = np.ones(len(order), dtype=bool)
    first[1:] = hi[order][1:] != hi[order][:-1]
    owner = np.full(ncand, -1, dtype=np.int64)
    owner[hi[order][first]] = ui[order][first]

    is_land = land_area >= LAND_MIN_FRAC * CELL_AREA
    is_island = np.zeros(ncand, dtype=bool)

    # 岛屿规则：小岛所在格保留
    key_of = {(int(q), int(r)): k for k, (q, r) in enumerate(zip(cq, cr))}
    n_isl_parts = 0
    for k, u in enumerate(units):
        parts = list(getattr(u["geom"], "geoms", [u["geom"]]))
        parts_ll = list(getattr(u["geom_ll"], "geoms", [u["geom_ll"]]))
        if len(parts) != len(parts_ll):
            parts_ll = [None] * len(parts)
        for pg, pll in zip(parts, parts_ll):
            a = pg.area
            rp = pg.representative_point()
            lat = pll.representative_point().y if pll is not None else INV.transform(rp.x, rp.y)[1]
            if a < ISLAND_MIN_KM2 and lat >= NANHAI_LAT:
                continue
            q, r = xy_axial(rp.x, rp.y)
            c = key_of.get((int(q), int(r)))
            if c is None or is_land[c]:
                continue
            is_land[c] = True
            is_island[c] = True
            n_isl_parts += 1
            if owner[c] < 0:
                owner[c] = k
    log(f"岛礁规则新增陆地格 {int(is_island.sum())}")

    # 每个单元至少拥有 1 个陆地格（小单元如澳门）
    forced = []
    owned = set(owner[is_land].tolist())
    unit_order = sorted(range(len(units)), key=lambda k: units[k]["area_km2"])
    locked = set()
    for k in unit_order:
        if k in owned:
            continue
        sel = np.where(ui == k)[0]
        if not len(sel):
            raise SystemExit(f"单元 {units[k]['name']} 与任何格子都不相交")
        cand = sorted(sel, key=lambda s: -area[s])
        pick = None
        for s in cand:
            if hi[s] not in locked:
                pick = hi[s]
                break
        if pick is None:
            pick = hi[cand[0]]
        prev = owner[pick]
        owner[pick] = k
        is_land[pick] = True
        locked.add(int(pick))
        owned.add(k)
        forced.append((units[k]["name"], units[prev]["name"] if prev >= 0 else None))
    log(f"强制归属 {len(forced)}: {forced}")

    # 近海圈
    ring = np.zeros(ncand, dtype=np.int8)  # 0 非海；1 coast；2 water
    frontier = set(np.where(is_land)[0].tolist())
    seen = set(frontier)
    for d in range(1, SEA_RINGS + 1):
        nxt = set()
        for c in frontier:
            q, r = int(cq[c]), int(cr[c])
            for dq, dr in HEX_NEIGHBORS:
                k = key_of.get((q + dq, r + dr))
                if k is not None and k not in seen and not is_land[k]:
                    seen.add(k)
                    nxt.add(k)
                    ring[k] = d
        frontier = nxt

    sel = np.where(is_land | (ring > 0))[0]
    # 稳定顺序：按 r 再按 q
    sel = sel[np.lexsort((cq[sel], cr[sel]))]
    remap = np.full(ncand, -1, dtype=np.int64)
    remap[sel] = np.arange(len(sel))
    pm = (remap[hi] >= 0) & is_land[hi]
    pairs = {"cell": remap[hi[pm]], "unit": ui[pm], "area": area[pm]}
    cells = {
        "q": cq[sel], "r": cr[sel], "x": cx[sel], "y": cy[sel],
        "land": is_land[sel], "island": is_island[sel] & is_land[sel], "ring": ring[sel],
        "owner": np.where(is_land[sel], owner[sel], -1), "land_area": land_area[sel],
    }
    lon, lat = INV.transform(cells["x"], cells["y"])
    cells["lon"], cells["lat"] = np.asarray(lon), np.asarray(lat)
    cells["n"] = len(sel)
    cells["hexes"] = hexes[sel]
    info = {"candidates": ncand, "forced": forced, "island_cells": int(cells["island"].sum()), "island_parts": n_isl_parts}
    log(f"网格完成：陆地格 {int(cells['land'].sum())}，近海格 {int((cells['ring'] > 0).sum())}，{time.time() - t0:.1f}s")
    return cells, pairs, info


class CellLookup:
    """轴坐标 -> 格子下标的稠密查找表。"""

    def __init__(self, cells):
        self.q0, self.r0 = int(cells["q"].min()), int(cells["r"].min())
        w = int(cells["q"].max()) - self.q0 + 1
        h = int(cells["r"].max()) - self.r0 + 1
        self.tab = np.full((w, h), -1, dtype=np.int64)
        self.tab[cells["q"] - self.q0, cells["r"] - self.r0] = np.arange(cells["n"])

    def at(self, q, r):
        q = np.asarray(q) - self.q0
        r = np.asarray(r) - self.r0
        ok = (q >= 0) & (r >= 0) & (q < self.tab.shape[0]) & (r < self.tab.shape[1])
        out = np.full(q.shape, -1, dtype=np.int64)
        out[ok] = self.tab[q[ok], r[ok]]
        return out

    def at_lonlat(self, lon, lat):
        from grid_common import FWD
        x, y = FWD.transform(lon, lat)
        q, r = xy_axial(x, y)
        return self.at(q, r)


def _raster_rows(src, chunk=256):
    tr = src.transform
    for row0 in range(0, src.height, chunk):
        h = min(chunk, src.height - row0)
        data = src.read(1, window=((row0, row0 + h), (0, src.width)))
        cols = np.arange(src.width)
        rows = np.arange(row0, row0 + h)
        lon = tr.c + (cols + 0.5) * tr.a
        lat = tr.f + (rows + 0.5) * tr.e
        yield data, lon, lat


def aggregate_rasters(cells, lut):
    """高程：均值与标准差；地表覆盖：各类像元计数。只发布格子聚合值。"""
    from grid_common import FWD
    n = cells["n"]
    t0 = time.time()
    esum = np.zeros(n)
    esq = np.zeros(n)
    ecnt = np.zeros(n)
    with rasterio.open(GEO / "elevation.tif") as src:
        nod = src.nodata
        for data, lon, lat in _raster_rows(src):
            LON, LAT = np.meshgrid(lon, lat)
            m = data != nod
            if not m.any():
                continue
            x, y = FWD.transform(LON[m], LAT[m])
            q, r = xy_axial(x, y)
            idx = lut.at(q, r)
            ok = idx >= 0
            v = data[m][ok].astype(float)
            esum += np.bincount(idx[ok], weights=v, minlength=n)
            esq += np.bincount(idx[ok], weights=v * v, minlength=n)
            ecnt += np.bincount(idx[ok], minlength=n)
    log(f"高程聚合完成 {time.time() - t0:.1f}s")
    lc = np.zeros((n, 10), dtype=np.int64)
    with rasterio.open(GEO / "landcover.tif") as src:
        for data, lon, lat in _raster_rows(src, chunk=200):
            LON, LAT = np.meshgrid(lon, lat)
            m = (data != 255) & (data != 0) & (data <= 9)
            if not m.any():
                continue
            x, y = FWD.transform(LON[m], LAT[m])
            q, r = xy_axial(x, y)
            idx = lut.at(q, r)
            ok = idx >= 0
            code = data[m][ok].astype(np.int64)
            lc += np.bincount(idx[ok] * 10 + code, minlength=n * 10).reshape(n, 10)
    log(f"地表覆盖聚合完成 {time.time() - t0:.1f}s")
    with np.errstate(invalid="ignore", divide="ignore"):
        mean = np.where(ecnt > 0, esum / np.maximum(ecnt, 1), np.nan)
        var = np.where(ecnt > 1, esq / np.maximum(ecnt, 1) - mean ** 2, np.nan)
    std = np.sqrt(np.clip(var, 0, None))
    tot = lc[:, 1:].sum(axis=1)
    frac = {}
    for code, key in LC_KEYS.items():
        frac[key] = np.where(tot > 0, lc[:, code] / np.maximum(tot, 1), 0.0)
    mode = np.where(tot > 0, np.argmax(lc[:, 1:], axis=1) + 1, 0)
    return {"elev_mean": mean, "elev_std": std, "elev_n": ecnt, "lc_counts": lc, "lc_total": tot, "frac": frac, "lc_mode": mode}


def classify_terrain(cells, agg):
    n = cells["n"]
    fr = agg["frac"]
    elev = agg["elev_mean"]
    rel = agg["elev_std"]
    terr = np.empty(n, dtype=object)
    land_key = np.empty(n, dtype=object)
    for i in range(n):
        if not cells["land"][i]:
            terr[i] = "coast" if cells["ring"][i] == 1 else "water"
            land_key[i] = "water"
            continue
        mode = int(agg["lc_mode"][i])
        land_key[i] = LC_KEYS.get(mode) if mode else None
        has_lc = agg["lc_total"][i] > 0
        e = elev[i]
        s = rel[i]
        e_ok = np.isfinite(e)
        s_ok = np.isfinite(s)
        if cells["island"][i]:
            t = "island"
        elif has_lc and fr["water"][i] >= 0.5:
            t = "water"
        elif has_lc and fr["snow"][i] >= 0.4:
            t = "snow"
        elif has_lc and fr["urban"][i] >= 0.35:
            t = "urban"
        elif has_lc and fr["bare"][i] >= 0.5:
            t = "desert"
        elif e_ok and e >= 3000:
            t = "mountains" if (s_ok and s >= 350) else "plateau"
        elif s_ok and s >= 250:
            t = "mountains"
        elif s_ok and s >= 100:
            t = "hills"
        elif has_lc and fr["forest"][i] >= 0.5:
            t = "forest"
        elif has_lc and fr["wetland"][i] >= 0.3:
            t = "wetland"
        elif has_lc and (fr["grassland"][i] + fr["shrub"][i]) >= 0.5:
            t = "grassland"
        elif has_lc or e_ok:
            t = "plains"
        else:
            t = "island"  # 既无覆盖也无高程的极小陆地，只可能是岛礁
        terr[i] = t
    return terr, land_key


def mark_rivers(cells):
    g = load_geojson(GEO / "rivers.geojson")
    lines = [project_geom(shape(f["geometry"])) for f in g["features"]]
    tree = shapely.STRtree(np.array(lines, dtype=object))
    hi, _ = tree.query(cells["hexes"], predicate="intersects")
    river = np.zeros(cells["n"], dtype=bool)
    river[np.unique(hi)] = True
    river &= cells["land"]
    return river
