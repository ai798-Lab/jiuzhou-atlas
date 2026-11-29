"""城市、省份、设施落格与奇观评选。"""
import json
import math

import numpy as np
import pandas as pd
import shapely
from shapely.geometry import Point

from grid_common import (
    ECON, FAC, HEX_NEIGHBORS, RAW_DATAV, WON, first_url, nnum, proj_xy, truthy, xy_axial,
)

CENSUS_URL = "https://www.stats.gov.cn/sj/tjgb/rkpcgb/qgrkpcgb/202302/t20230206_1902006.html"

FEATURE_BITS = {"airport": 1, "port": 2, "rail_hub": 4, "power": 8, "nuclear": 16, "hydro_mega": 32,
                "university": 64, "wonder": 128}

TIER_RULE = ("按 2025 年 GDP 分级：≥10000 亿元为超大城市，≥4000 亿元或常住人口 ≥800 万为大城市，"
             "≥1500 亿元为中等城市，其余为小城市；GDP 缺时只看人口（≥800 万大城市，≥300 万中等城市）；"
             "估算值不参与分级。")

WONDER_RULES = {
    "world_heritage": "W1：联合国教科文组织《世界遗产名录》国内项目全部入选；本类按列入年份、再按遗产编号排序",
    "national_park": "W2：国务院批复正式设立的国家公园全部入选（候选区不入选）；本类按面积从大到小排序",
    "mega_project": "W5：有政府网或部委具体页面证明已建成投用的超级工程；本类按建成年份排序",
    "scenic_5a": ("W3 方案 B：已正式评定的国家 5A 级旅游景区，排除已作为世界遗产入选的，按评定年份升序、"
                  "同年按省代码与名称排序，每个省级单元至多 2 个，取前 30"),
    "university": ("W4 替代口径：教育部科研经费按校数据未取得，改按第二轮双一流建设学科数排序"
                   "（北大、清华自主确定学科排最前），按并列名次取前 20 名（第 20 名并列者全部入选）"),
}
WONDER_PRIORITY = {"world_heritage": 1, "national_park": 2, "mega_project": 2, "scenic_5a": 3, "university": 4}
TYPE_ORDER = ["world_heritage", "national_park", "mega_project", "scenic_5a", "university"]


def nearest_land(lut, cells, idx, x, y, max_ring=3, prov=None):
    """idx 不是陆地格（或不属于指定省）时，在周围 max_ring 圈内找最近的合格陆地格。"""
    ok = lambda k: cells["land"][k] and (prov is None or cells["prov_code"][k] == prov)  # noqa: E731
    if idx >= 0 and ok(idx):
        return idx
    q, r = xy_axial(x, y)
    q, r = int(q), int(r)
    best, bd = -1, 1e18
    for dq in range(-max_ring, max_ring + 1):
        for dr in range(-max_ring, max_ring + 1):
            if abs(dq + dr) > max_ring:
                continue
            k = int(lut.at(np.array([q + dq]), np.array([r + dr]))[0])
            if k < 0 or not ok(k):
                continue
            d = (cells["x"][k] - x) ** 2 + (cells["y"][k] - y) ** 2
            if d < bd:
                bd, best = d, k
    if best < 0 and prov is not None:
        return nearest_land(lut, cells, idx, x, y, max_ring, None)
    return best


def place(lut, cells, lon, lat, unit_idx=None, prov=None):
    """点落格：优先落在点所在省级单元的格子里（例如澳门的点不落到珠海的格子）。
    prov 可由数据表直接给出（如世界遗产的 province_primary），否则按点所在 DataV 边界判断。"""
    x, y = proj_xy(lon, lat)
    q, r = xy_axial(x, y)
    idx = int(lut.at(np.array([q]), np.array([r]))[0])
    if prov is None and unit_idx is not None:
        a = unit_idx.find(lon, lat)
        prov = unit_idx.prov_of.get(a) if a else None
    return nearest_land(lut, cells, idx, x, y, prov=prov), x, y


class UnitIndex:
    """经纬度点 -> 地级单元 adcode（DataV 边界）。"""

    def __init__(self, units):
        self.units = units
        self.tree = shapely.STRtree(np.array([u["geom_ll"] for u in units], dtype=object))
        self.prov_of = {u["adcode"]: u["prov"] for u in units}

    def find(self, lon, lat):
        p = Point(lon, lat)
        hits = self.tree.query(p, predicate="intersects")
        if len(hits):
            return self.units[int(hits[0])]["adcode"]
        k = self.tree.nearest(p)
        if k is not None and self.units[int(k)]["geom_ll"].distance(p) < 0.2:
            return self.units[int(k)]["adcode"]
        return None


def datav_centers():
    out = {}
    for f in sorted(RAW_DATAV.glob("*.json")):
        try:
            g = json.loads(f.read_text(encoding="utf-8"))
        except Exception:
            continue
        for ft in g.get("features", []):
            p = ft.get("properties", {})
            a = p.get("adcode")
            if a is None or not isinstance(p.get("center"), list):
                continue
            out.setdefault(str(a), p["center"])
    return out


def split_sources(note):
    """'名称 URL；名称 URL' -> [{name,url}]"""
    out = []
    if not isinstance(note, str):
        return out
    for part in note.split("；"):
        part = part.strip()
        if not part:
            continue
        url = first_url(part)
        name = part.replace(url, "").strip(" ：:") if url else part
        if not url and "人口普查公报" in part:
            url = CENSUS_URL
        out.append({"name": name or url, "url": url or ""})
    return out


def facility_tables(units_idx):
    uni = pd.read_csv(FAC / "universities.csv", dtype={"city_adcode": str, "code": str})
    air = pd.read_csv(FAC / "airports.csv", dtype={"city_adcode": str})
    air2 = pd.read_csv(FAC / "airports_hk_mo_tw.csv")
    ports = pd.read_csv(FAC / "ports.csv", dtype={"city_adcode": str})
    power = pd.read_csv(FAC / "power_plants.csv", dtype={"city_adcode": str}, low_memory=False)
    rail = pd.read_csv(FAC / "rail_hubs.csv", dtype={"city_adcode": str})
    air2["city_adcode"] = [units_idx.find(lo, la) for lo, la in zip(air2.lon, air2.lat)]
    return uni, air, air2, ports, power, rail


def build_facilities(cells, lut, units, unit_idx):
    """返回 (每格设施位集合, 每单元设施汇总, 每省设施汇总, 落点日志)。"""
    n = cells["n"]
    fbits = np.zeros(n, dtype=np.int64)
    uni, air, air2, ports, power, rail = facility_tables(unit_idx)
    city = {u["adcode"]: {"universities": 0, "universities_undergrad": 0, "universities_vocational": 0,
                          "double_first_class": 0, "airports": [], "ports": [],
                          "power_plants": 0, "power_capacity_mw": 0.0, "nuclear": [], "mega_hydro": [],
                          "rail_hub": False} for u in units}
    plog = {"unplaced": [], "not_drawn": []}

    def mark(lon, lat, feat, label):
        k, _, _ = place(lut, cells, lon, lat, unit_idx)
        if k < 0:
            plog["unplaced"].append(f"{feat}:{label}")
            return
        fbits[k] |= FEATURE_BITS[feat]

    # 高校（教育部普通高校名单全部本科 + 高职专科，另加港澳高校；不含成人高校）：坐标为城市驻地
    # 港澳高校不分本专科，只计入 universities 总数
    lvl_key = {"本科": "universities_undergrad", "专科": "universities_vocational"}
    for r in uni.itertuples():
        a = r.city_adcode
        if a in city:
            city[a]["universities"] += 1
            if r.level in lvl_key:
                city[a][lvl_key[r.level]] += 1
            if truthy(r.is_double_first_class):
                city[a]["double_first_class"] += 1
        mark(r.lon, r.lat, "university", r.name)
    # 机场
    for r in air.itertuples():
        if r.city_adcode in city:
            city[r.city_adcode]["airports"].append(r.name)
        mark(r.lon, r.lat, "airport", r.name)
    for r in air2.itertuples():
        # 港澳台补充表按登记口径归组：金门、马祖南竿、北竿虽然坐标落在福建边界内，统计上归台湾省
        a = "710000" if r.province == "台湾省" else r.city_adcode
        if a in city:
            city[a]["airports"].append(r.name)
        mark(r.lon, r.lat, "airport", r.name)
    # 港口：省级合计/差额/占位坐标不画点，只进城市（或省）汇总
    for r in ports.itertuples():
        placeholder = truthy(r.coord_is_placeholder) or truthy(r.is_province_total)
        if isinstance(r.city_adcode, str) and r.city_adcode in city and not truthy(r.coord_is_placeholder):
            city[r.city_adcode]["ports"].append(r.name)
        if placeholder:
            plog["not_drawn"].append(f"港口：{r.name}")
            continue
        mark(r.lon, r.lat, "port", r.name)
    # 运行核电单独计数，不受 300MW 门槛限制（石岛湾高温气冷堆示范工程 150MW 也算运行核电）
    nuc_all = power[power.is_nuclear_operating.map(truthy) & power.count_in_totals.map(truthy)
                    & (power.capacity_mw < 300)]
    for r in nuc_all.itertuples():
        nm = r.name_zh if isinstance(r.name_zh, str) and r.name_zh else r.name
        if r.city_adcode in city:
            city[r.city_adcode]["nuclear"].append(nm)
        mark(r.lon, r.lat, "nuclear", nm)
    # 电站：≥300MW，去重后计入汇总的、未停运的
    pw = power[(power.capacity_mw >= 300) & power.count_in_totals.map(truthy) & (power.status.fillna("") != "已停运")]
    for r in pw.itertuples():
        a = r.city_adcode
        nm = r.name_zh if isinstance(r.name_zh, str) and r.name_zh else r.name
        if a in city:
            city[a]["power_plants"] += 1
            city[a]["power_capacity_mw"] += float(r.capacity_mw)
            if truthy(r.is_nuclear_operating):
                city[a]["nuclear"].append(nm)
            if truthy(r.is_mega_hydro):
                city[a]["mega_hydro"].append(nm)
        mark(r.lon, r.lat, "power", nm)
        if truthy(r.is_nuclear_operating):
            mark(r.lon, r.lat, "nuclear", nm)
        if truthy(r.is_mega_hydro):
            mark(r.lon, r.lat, "hydro_mega", nm)
    # 高铁枢纽（八纵八横节点城市，城市驻地）
    for r in rail.itertuples():
        if r.city_adcode in city:
            city[r.city_adcode]["rail_hub"] = True
        mark(r.lon, r.lat, "rail_hub", r.name)
    for v in city.values():
        v["power_capacity_mw"] = round(v["power_capacity_mw"], 1)

    # 省级汇总
    unit_prov = {u["adcode"]: u["prov"] for u in units}
    prov = {}
    for a, v in city.items():
        p = prov.setdefault(unit_prov[a], {"universities": 0, "universities_undergrad": 0,
                                           "universities_vocational": 0,
                                           "double_first_class": 0, "airports": 0,
                                           "power_plants": 0, "power_capacity_mw": 0.0, "nuclear_plants": 0,
                                           "rail_hubs": 0})
        p["airports"] += len(v["airports"])
        p["power_plants"] += v["power_plants"]
        p["power_capacity_mw"] += v["power_capacity_mw"]
        p["nuclear_plants"] += len(v["nuclear"])
        p["rail_hubs"] += int(v["rail_hub"])
    # 省级高校数按教育部名单的所属省份计（与教育部公布的分省数一致）；河北工业大学（校址天津）计河北、
    # 西藏民族大学（校址陕西咸阳）计西藏，所以这两省的省级数与下属城市相加差 1 所
    lk = pd.read_csv(FAC / "_city_lookup.csv", dtype=str)
    prov_name2code = dict(zip(lk.province, lk.prov_adcode))
    prov_name2code.update({"香港特别行政区": "810000", "澳门特别行政区": "820000"})
    for r in uni.itertuples():
        pa = prov_name2code.get(r.province)
        if pa is None or pa not in prov:
            continue
        prov[pa]["universities"] += 1
        if r.level in lvl_key:
            prov[pa][lvl_key[r.level]] += 1
        if truthy(r.is_double_first_class):
            prov[pa]["double_first_class"] += 1
    pt = pd.read_csv(FAC / "ports_province_totals.csv")
    port_tot = {}
    for r in pt.itertuples():
        if isinstance(r.province, str) and r.province and r.level != "total":
            port_tot.setdefault(r.province, 0.0)
            port_tot[r.province] += float(r.cargo_wan_tons) if not pd.isna(r.cargo_wan_tons) else 0.0
    # 香港、澳门：交通运输部口径不含，用 ports.csv 的特区行（澳门只含货柜货物毛重）
    for r in ports[(ports.row_kind == "region") & ~ports.coord_is_placeholder.map(truthy)].itertuples():
        if not pd.isna(r.cargo_wan_tons):
            port_tot[r.province] = float(r.cargo_wan_tons)
    for p in prov.values():
        p["power_capacity_mw"] = round(p["power_capacity_mw"], 1)
    # 港澳高校不分本专科：分项记缺，只留总数
    for a in ("810000", "820000"):
        for d in (city.get(a), prov.get(a)):
            if d is not None:
                d["universities_undergrad"] = None
                d["universities_vocational"] = None
    # 台湾省：教育部名单不含台湾地区高校，高校数记缺
    for a in ("710000",):
        uk = ("universities", "universities_undergrad", "universities_vocational", "double_first_class")
        if a in city:
            for k in uk:
                city[a][k] = None
            city[a]["ports"] = None
        if a in prov:
            for k in uk:
                prov[a][k] = None
    return fbits, city, prov, port_tot, plog


# ------------------------------------------------------------------ 奇观
def build_wonders(cells, lut, unit_idx=None):
    out = []
    # W1 世界遗产
    wh = pd.read_csv(WON / "world_heritage.csv")
    wh = wh.sort_values(["year_inscribed", "id_no"]).reset_index(drop=True)
    pnames = pd.read_csv(ECON / "provinces.csv", dtype={"adcode": str})
    pcode = dict(zip(pnames.name, pnames.adcode))
    s5 = pd.read_csv(WON / "scenic_5a.csv", dtype={"province_adcode": str, "whc_overlap": str})
    also = {}
    for r in s5[s5.whc_overlap.notna()].itertuples():
        for wid in str(r.whc_overlap).replace("；", ";").split(";"):
            wid = wid.strip().split(".")[0]
            if wid:
                also.setdefault(wid, []).append(f"5A 景区：{r.name}")
    for k, r in enumerate(wh.itertuples(), 1):
        out.append({"name": r.name_cn, "type": "world_heritage", "rank": k, "lon": r.lon, "lat": r.lat,
                    "approx": int(r.n_components_cn or 1) > 1,
                    "approx_note": ("系列遗产只放一个代表组成部分点：" + str(r.coord_method).replace("中国境内", "国内")) if int(r.n_components_cn or 1) > 1 else "",
                    "source": f"https://whc.unesco.org/en/list/{int(r.id_no)}",
                    "extra": {"year_inscribed": int(r.year_inscribed), "category": r.category, "unesco_id": int(r.id_no),
                              "provinces": r.province},
                    "also_in": also.get(str(int(r.id_no)), []), "prov_hint": pcode.get(r.province_primary)})
    # W2 国家公园
    np_ = pd.read_csv(WON / "national_parks.csv")
    est = np_[np_.status == "established"].sort_values("area_km2", ascending=False)
    for k, r in enumerate(est.itertuples(), 1):
        out.append({"name": r.name, "type": "national_park", "rank": k, "lon": r.lon, "lat": r.lat,
                    "approx": True, "approx_note": "国家公园范围很大，点位是代表性县级单元中心点的均值：" + str(r.coord_method),
                    "source": first_url(r.source_url) or "",
                    "extra": {"area_km2": nnum(r.area_km2), "established": r.established, "provinces": r.provinces},
                    "also_in": []})
    # W5 超级工程
    mp = pd.read_csv(WON / "mega_projects.csv")
    mp["year"] = mp.status.str.extract(r"(\d{4})").astype(float)
    mp = mp.sort_values(["year", "name"])
    for k, r in enumerate(mp.itertuples(), 1):
        out.append({"name": r.name, "type": "mega_project", "rank": k, "lon": r.lon, "lat": r.lat,
                    "approx": truthy(r.estimated) or "村点" in str(r.coord_method),
                    "approx_note": str(r.coord_method),
                    "source": first_url(r.source_url) or "",
                    "extra": {"status": r.status, "kind": r.type, "provinces": r.provinces},
                    "also_in": []})
    # W3 5A 景区 方案 B
    rated = s5[(s5.status == "rated") & s5.whc_overlap.isna() & s5.year_rated.notna()].copy()
    rated["year_rated"] = rated.year_rated.astype(float)
    rated = rated.sort_values(["year_rated", "province_adcode", "name"])
    per_prov, picked = {}, []
    for r in rated.itertuples():
        if per_prov.get(r.province_adcode, 0) >= 2:
            continue
        per_prov[r.province_adcode] = per_prov.get(r.province_adcode, 0) + 1
        picked.append(r)
        if len(picked) >= 30:
            break
    for k, r in enumerate(picked, 1):
        out.append({"name": r.name, "type": "scenic_5a", "rank": k, "lon": r.lon, "lat": r.lat,
                    "approx": truthy(r.approx), "approx_note": str(r.coord_method) if truthy(r.approx) else "",
                    "source": "https://sjfw.mct.gov.cn/site/dataservice/rural?type=10",
                    "extra": {"year_rated": int(r.year_rated), "city": r.city},
                    "also_in": []})
    # W4 高校（双一流学科数替代口径）
    dr = pd.read_csv(FAC / "universities_dfc_ranking.csv")
    uni = pd.read_csv(FAC / "universities.csv")
    dr["self"] = dr.dfc_self_determined.map(truthy)
    dr["sortkey"] = np.where(dr["self"], 1e9, dr.dfc_discipline_count.fillna(-1))
    dr = dr.sort_values(["sortkey", "name"], ascending=[False, True]).reset_index(drop=True)
    ranks = []
    for i, r in enumerate(dr.itertuples()):
        if i and r.sortkey == dr.sortkey.iloc[i - 1]:
            ranks.append(ranks[-1])
        else:
            ranks.append(i + 1)
    dr["rank"] = ranks
    for r in dr[dr["rank"] <= 20].itertuples():
        m = uni[uni.name == r.name]
        if m.empty:
            raise SystemExit(f"高校 {r.name} 在 universities.csv 找不到坐标")
        u = m.iloc[0]
        out.append({"name": r.name, "type": "university", "rank": int(r.rank), "lon": float(u.lon), "lat": float(u.lat),
                    "approx": True, "approx_note": "教育部名单无校址坐标，点位为所在城市政府驻地",
                    "source": "http://www.moe.gov.cn/srcsite/A22/s7065/202202/t20220211_598710.html",
                    "extra": {"dfc_discipline_count": nnum(r.dfc_discipline_count), "self_determined": bool(r.self),
                              "city": r.city},
                    "also_in": []})

    # 落格、一格一图标
    placed = []
    for w in out:
        k, x, y = place(lut, cells, w["lon"], w["lat"], unit_idx, prov=w.get("prov_hint"))
        if k < 0:
            raise SystemExit(f"奇观 {w['name']} 找不到陆地格")
        w["_k"] = k
        w["xy"] = [round(float(x), 1), round(float(y), 1)]
        placed.append(w)
    by_cell = {}
    for w in placed:
        by_cell.setdefault(w["_k"], []).append(w)
    for k, ws in by_cell.items():
        ws.sort(key=lambda w: (WONDER_PRIORITY[w["type"]], TYPE_ORDER.index(w["type"]), w["rank"]))
        for j, w in enumerate(ws):
            w["icon"] = j == 0
            w["same_cell"] = [o["name"] for o in ws if o is not w]
    res = []
    for i, w in enumerate(sorted(placed, key=lambda w: (TYPE_ORDER.index(w["type"]), w["rank"])), 1):
        k = w.pop("_k")
        res.append({
            "id": f"w{i:03d}", "name": w["name"], "type": w["type"], "rule": WONDER_RULES[w["type"]],
            "rank": w["rank"], "priority": WONDER_PRIORITY[w["type"]],
            "xy": w["xy"], "cell": [int(cells["q"][k]), int(cells["r"][k])],
            "lonlat": [round(float(w["lon"]), 4), round(float(w["lat"]), 4)],
            "approx": bool(w["approx"]), "approx_note": w["approx_note"],
            "source": w["source"], "icon": w["icon"], "same_cell": w["same_cell"], "also_in": w["also_in"],
            "extra": w["extra"],
        })
    return res


# ------------------------------------------------------------------ 城市与省份
# 2026-11-29 校对更正的产业补充指标（Codex 复核对照原始公报）：None＝该值年份或范围不对，不发布
EXTRA_FIX = {
    "330600": {"rd_intensity_pct": None}, "340600": {"rd_intensity_pct": None},  # 2024 年值
    "360900": {"rd_intensity_pct": None}, "370100": {"rd_intensity_pct": None},
    "371500": {"rd_intensity_pct": None}, "445300": {"rd_intensity_pct": None},
    "510900": {"rd_intensity_pct": None},
    "360500": {"rd_intensity_pct": 2.01},  # 原取渝水区 2.02%，全市为 2.01%
    "210200": {"hightech_mfg_share_of_industry_pct": None},  # 原值是年鉴附录里的 2024 年全国公报数
    "440200": {"industry_share_of_gdp_pct": None}, "621200": {"industry_share_of_gdp_pct": None},
    "653100": {"industry_share_of_gdp_pct": None},  # 分子是规上工业，不是全部工业
    "130600": {"industry_share_of_gdp_pct": 26.27, "finance_share_of_gdp_pct": 6.89,
               "info_software_share_of_gdp_pct": 2.52},  # 分子不含定州，分母改用同范围 4540.3 亿元
}


def tier_of(pop, gdp):
    if gdp is not None:
        if gdp >= 10000:
            return "megacity"
        if gdp >= 4000 or (pop is not None and pop >= 800):
            return "large"
        if gdp >= 1500:
            return "medium"
        return "small"
    # 缺 GDP 时只有“常住人口 ≥800 万”这条能分级，其余记未分级（2026-11-29：原来缺数据的单元一律标“小城市”）
    if pop is not None and pop >= 800:
        return "large"
    return None


def build_cities(cells, lut, units, pref_df, prov_df, unit_est, fac_city):
    centers = datav_centers()
    wf = pd.read_csv(ECON / "workforce_by_city.csv", dtype={"adcode": str})
    wf = {r.adcode: r for r in wf.itertuples()}
    spec = pd.read_csv(FAC / "city_specialties.csv", dtype={"city_adcode": str})
    clus = pd.read_csv(WON / "city_clusters.csv", dtype={"member_adcode": str})
    pref_by = {r.adcode: r for r in pref_df.itertuples()}
    prov_by = {r.adcode: r for r in prov_df.itertuples()}
    owner = cells["owner"]
    out = []
    for k, u in enumerate(units):
        a = u["adcode"]
        r = pref_by[a]
        whole = r.unit_type in ("municipality_whole", "sar_whole", "taiwan_whole")
        pv = prov_by.get(u["prov"]) if whole else None
        pop = nnum(r.population_wan)
        gdp = nnum(r.gdp_yi)
        gpc = nnum(r.gdp_per_capita_yuan)
        ter = nnum(r.tertiary_share)
        if whole and pv is not None:
            pop = pop if pop is not None else nnum(pv.population_wan)
            gdp = gdp if gdp is not None else nnum(pv.gdp_yi)
            gpc = gpc if gpc is not None else nnum(pv.gdp_per_capita_yuan)
            ter = ter if ter is not None else nnum(pv.tertiary_share)
        if r.data_status == "overlap_in_host":
            pop = gdp = gpc = ter = None
        stats = {"population_wan": pop, "gdp_yi": gdp, "gdp_per_capita_yuan": gpc, "tertiary_share": ter}
        if whole and pv is not None:
            stats["primary_share"] = nnum(pv.primary_share)
            stats["secondary_share"] = nnum(pv.secondary_share)
        srcs = []
        if isinstance(r.source_url, str) and r.source_url.startswith("http"):
            srcs.append({"name": f"{u['name']} 2025 年统计公报或官方数据", "url": r.source_url})
        if isinstance(r.note, str):
            for url in dict.fromkeys(first_url(x) for x in r.note.split("；") if first_url(x)):
                if url != r.source_url:
                    srcs.append({"name": "补充来源", "url": url})
        w = wf.get(a)
        if w is not None:
            # hightech_enterprises 不发布：85 条里至少 32 条是当年新认定数、规上企业数或“突破X家”，口径混杂不能排名（2026-11-29 校对）
            for key in ("rd_intensity_pct", "hightech_mfg_share_of_industry_pct",
                        "finance_share_of_gdp_pct", "industry_share_of_gdp_pct", "info_software_share_of_gdp_pct"):
                v = nnum(getattr(w, key))
                if a in EXTRA_FIX and key in EXTRA_FIX[a]:
                    v = EXTRA_FIX[a][key]
                if v is not None:
                    stats[key] = v
            if isinstance(w.source_url, str) and w.source_url.startswith("http") and w.source_url not in [s["url"] for s in srcs]:
                srcs.append({"name": "产业结构补充指标来源", "url": w.source_url})
        est = {}
        for col in ("population_wan", "gdp_yi"):
            e = unit_est.get((a, col))
            if e:
                est[col] = e
        status_note = None
        if r.data_status == "overlap_in_host":
            status_note = ("新疆生产建设兵团师市：自治区统计公报把兵团的 GDP 与人口计入所在地州或分片总量，本页按这个口径不单列。"
                           "师市自己另有发布（多为“师市合一”口径，含所属团场，范围和地图上的城市边界不同），未采用")
        elif r.data_status == "missing":
            status_note = "2025 年 GDP 与常住人口均未取得公开数据"
        elif r.data_status == "partial":
            status_note = "2025 年只取得 " + ("GDP" if gdp is not None else "常住人口") + "，另一项未公开或未取得"
        # 位置：政府驻地（DataV center，GCJ-02 未转换，偏差数百米）
        c = centers.get(a)
        if c is None:
            rp = u["geom_ll"].representative_point()
            c = [rp.x, rp.y]
            loc_note = "无驻地坐标，取多边形内点"
        else:
            loc_note = "政府驻地（DataV 中心点）"
        x, y = proj_xy(c[0], c[1])
        q, rr = xy_axial(x, y)
        ci = int(lut.at(np.array([q]), np.array([rr]))[0])
        if ci < 0 or owner[ci] != k:
            # 驻地所在格归了邻市时，改用本单元自己的格子里离驻地最近的一个
            own = np.where(owner == k)[0]
            ci = int(own[np.argmin((cells["x"][own] - x) ** 2 + (cells["y"][own] - y) ** 2)])
        sp = spec[spec.city_adcode == a]
        specialties = [{"district_type": s.district_type, "label": s.label, "evidence": s.evidence,
                        "source_url": s.source_url, "rule": s.rule, "data_year": nnum(s.data_year)}
                       for s in sp.itertuples()]
        primary = next((s for s, row in zip(specialties, sp.itertuples()) if truthy(row.is_primary)), None)
        if primary is None and specialties:
            primary = specialties[0]
        cl = clus[clus.member_adcode == a]
        clusters = list(dict.fromkeys(cl.cluster_name.tolist()))
        cdet = [{"name": x.cluster_name, "tier": x.tier, "plan_level": x.plan_level, "partial": (not pd.isna(x.partial)) and float(x.partial) == 1,
                 "role": x.role, "source_url": x.source_url} for x in cl.itertuples()]
        fac = fac_city[a]
        tier = tier_of(pop, gdp)
        out.append({
            "adcode": a, "name": u["name"], "province_adcode": u["prov"], "unit_type": r.unit_type, "year": 2025,
            "xy": [round(float(x), 1), round(float(y), 1)], "cell": [int(cells["q"][ci]), int(cells["r"][ci])],
            "lonlat": [round(float(c[0]), 4), round(float(c[1]), 4)], "location_note": loc_note,
            "stats": stats, "data_status": r.data_status, "status_note": status_note,
            "estimated_fields": ",".join(dict.fromkeys(
                [x for x in (r.estimated_fields.split(",") if isinstance(r.estimated_fields, str) else []) if x]
                + list((est or {}).keys()))) or None,
            "stats_note": r.note if isinstance(r.note, str) and r.data_status != "overlap_in_host" else None,
            "estimates": est or None,
            "specialty": primary, "specialties": specialties,
            "clusters": clusters, "clusters_detail": cdet,
            "facilities": fac, "tier": tier, "sources": srcs,
        })
    return out


def build_provinces(units, prov_df, fac_prov, port_tot):
    out = []
    by = {}
    for u in units:
        by.setdefault(u["prov"], []).append(u["geom"])
    cols = ["population_wan", "gdp_yi", "gdp_per_capita_yuan", "primary_share", "secondary_share", "tertiary_share",
            "urbanization_rate", "disposable_income_per_capita_yuan", "college_per_100k", "area_km2"]
    notes = {
        "710000": "人口为 2025 年底户籍人口（台湾地区内务主管部门），非常住人口口径；GDP 按年均汇率折算人民币",
        "810000": "人口为特区政府统计处 2025 年底人口估计；GDP 按统计处公布的人民币年均汇率折算；人均 GDP 为统计处按年中人口计算的值；三次产业结构是统计处已发布的最新一年（2024 年，基本价格），不是 2025 年",
        "820000": "人口为统计暨普查局 2025 年终人口；GDP 按 1 港元 = 1.03 澳门元联系汇率再折算人民币；三次产业结构是统计局已发布的最新一年（2024 年初步数），不是 2025 年；原表只列第二、三产业，第一产业未单列，所以显示“缺”",
    }
    for r in prov_df.itertuples():
        a = r.adcode
        geom = shapely.union_all(np.array(by[a], dtype=object))
        parts = list(getattr(geom, "geoms", [geom]))
        big = max(parts, key=lambda g: g.area)
        try:
            from shapely.ops import polylabel
            lab = polylabel(big, tolerance=2.0)
        except Exception:
            lab = big.representative_point()
        stats = {c: nnum(getattr(r, c)) for c in cols}
        f = dict(fac_prov.get(a, {}))
        f["port_cargo_wan_tons"] = round(port_tot[r.name], 1) if r.name in port_tot else None
        out.append({
            "adcode": a, "name": r.name, "year": int(r.year), "centroid_xy": [round(lab.x, 1), round(lab.y, 1)],
            "stats": stats,
            "estimated_fields": r.estimated_fields if isinstance(r.estimated_fields, str) else None,
            "estimate_method": r.estimate_method if isinstance(r.estimate_method, str) else None,
            "note": notes.get(a), "facilities": f,
            "sources": split_sources(r.source_note),
        })
    return out
