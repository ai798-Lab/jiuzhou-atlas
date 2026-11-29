"""电站清洗：WRI Global Power Plant Database v1.3（2021）国内（含港澳、台湾省）装机 ≥300MW，
外加官方名单补录：核电按中国核能行业协会《全国核电运行情况（2025年1-12月）》表3 逐台机组汇总到核电厂，
乌东德水电站按三峡集团公告补录。

用法：python -I facilities_power_plants.py <gppd.csv> <city_lookup.csv> <prefectures.geojson> <provinces.geojson>
                                         <nuclear_cnea2025.csv> <out_dir>
省市归属：电站坐标落在哪个地级单元多边形里（DataV 边界，GCJ-02，与 WGS84 有几百米偏差）；
          落在多边形外（海边、海岛）的取 0.2° 内最近的多边形；再不行用最近县级驻地。
去重：坐标完全相同、主燃料相同的记录视为同一电站的重复登记，dup_group 标组号，
      组内只有装机最大的一条 count_in_totals=True，汇总装机时只算这一条。
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from shapely.geometry import Point, shape
from shapely.strtree import STRtree

SRC_GPPD = "https://github.com/wri/global-power-plant-database"
SRC_CNEA = "https://nnsa.mee.gov.cn/ywdt/hyzx/202602/t20260206_1143783.html"
SRC_WDD = "https://www.ctg.com.cn/sxjt/xwzx55/ttxw15/2024081103314068130/index.html"
SRC_TW = "https://m.thepaper.cn/newsDetail_forward_30836894"
SRC_CYPC = "http://www.cypc.com.cn/cypc/ywtx/slfdyw71/index.html"
SRC_BHT = "https://www.ctg.com.cn/sxjt/xwzx55/dmtj31/2024081108382463661/index.html"
SRC_LT = "http://www.tiane.gov.cn/xxgk/xzbmwj/P020231114403894228502.pdf"
SRC_LT2 = "http://paper.cnstock.com/html/2026-10/16/content_2277844.htm"
# 乌东德坝址近似坐标（金沙江干流，禄劝/会东交界）
WDD_LONLAT = (102.630, 26.333)
# 官方装机口径（2026-11-28 核对）。坐标只改白鹤滩：GPPD 给的 (103.6484, 28.2606) 实为溪洛渡坝址
HYDRO_OFFICIAL = {
    "Baihetan Dam": dict(
        name_zh="白鹤滩水电站", capacity_mw=16000.0, data_year=2022, source="长江电力 / 三峡集团",
        capacity_source="长江电力官网“水力发电业务”：16 台 1000MW 机组，总装机 16000MW；2022-12-20 全部机组投产（三峡集团）",
        source_url=SRC_CYPC + " ; " + SRC_BHT, lonlat=(102.903, 27.215),
        note="GPPD 装机 13,050MW 为在建期口径，坐标误为溪洛渡坝址；已按官方改为 16,000MW。坝址在四川宁南县白鹤滩镇与云南巧家县大寨乡交界（三峡建工竣工环保验收文件），"
             "坐标为坝址河段近似值（对照 rivers.geojson 金沙江干流线取点，偏差估计 ≤5km），approx=true"),
    "Xiluodu": dict(
        name_zh="溪洛渡水电站", capacity_mw=13860.0, data_year=2014, source="长江电力",
        capacity_source="长江电力官网“水力发电业务”：18 台 770MW 机组，总装机 13860MW；2014 年 6 月底全部投产",
        source_url=SRC_CYPC, note="GPPD 装机 12,600MW 为旧口径，已按官方改为 13,860MW；坐标沿用 GPPD（四川雷波/云南永善交界）"),
    "Xiangjiaba": dict(
        name_zh="向家坝水电站", capacity_mw=6400.0, data_year=2014, source="长江电力",
        capacity_source="长江电力官网“水力发电业务”：8 台 800MW 机组；三峡集团 2014 年公告装机 640 万千瓦（长江电力六座电站合计 7169.5 万千瓦按此口径）",
        source_url=SRC_CYPC, note="GPPD 装机 6,448MW，已按官方改为 6,400MW；坐标沿用 GPPD（四川宜宾/云南水富交界）"),
    "Longtan": dict(
        name_zh="龙滩水电站", capacity_mw=4900.0, data_year=2026, source="龙滩水电开发有限公司 / 上海证券报",
        capacity_source="一期 7 台 700MW 机组，总装机 4900MW（龙滩 8、9 号机组建设工程环评征求意见稿，2023）；8、9 号机组扩建 2026-10 仍待批复（上海证券报）",
        source_url=SRC_LT + " ; " + SRC_LT2,
        note="GPPD 装机 6,300MW 是规划终期（含未建的 8、9 号机组），已改为现有 4,900MW；因此不满足 ≥5GW 特大水电门槛"),
    "Nuozhadu": dict(
        name_zh="糯扎渡水电站", capacity_mw=5850.0, data_year=2014, source="国家能源局 / 云南省人民政府",
        capacity_source="9 台 650MW 机组，总装机 5850MW；2014-06-26 全部投产",
        source_url="https://www.yn.gov.cn/ywdt/ynyw/201406/t20140627_174018.html",
        note="与 GPPD 一致，补官方来源；坐标沿用 GPPD"),
    "Three Gorges Dam": dict(
        name_zh="三峡水电站", capacity_mw=22500.0, data_year=2012, source="长江电力",
        capacity_source="长江电力官网：32 台 700MW + 2 台 50MW，总装机 22500MW",
        source_url=SRC_CYPC, note="与 GPPD 一致，补官方来源；坐标沿用 GPPD"),
}
TW_NUC = {"Kuosheng": "核二厂（国圣）", "Maanshan": "核三厂（马鞍山）", "Chinshan": "核一厂（金山）"}


def load_admin(pref_path, prov_path):
    prov = {f["properties"]["adcode"]: f["properties"]["name"] for f in json.load(open(prov_path))["features"]}
    feats = json.load(open(pref_path))["features"]
    geoms = [shape(f["geometry"]) for f in feats]
    props = [f["properties"] for f in feats]
    return prov, geoms, props, STRtree(geoms)


def attribute(lon, lat, admin, lk):
    prov, geoms, props, tree = admin
    p = Point(lon, lat)
    hits = [i for i in tree.query(p) if geoms[i].contains(p)]
    how = "polygon"
    if not hits:
        i = tree.nearest(p)
        if geoms[i].distance(p) <= 0.2:
            hits, how = [i], "nearest_polygon_within_0.2deg"
    if hits:
        pr = props[hits[0]]
        return prov.get(pr["province_adcode"], ""), pr["name"], pr["adcode"], how
    d = ((lk.lonf - lon) * np.cos(np.radians(lat))) ** 2 + (lk.latf - lat) ** 2
    s = lk.loc[d.idxmin()]
    return s.province, s.city_name, s.city_adcode, "nearest_county_seat"


def main(src, lookup, pref, provj, nuc, out):
    admin = load_admin(pref, provj)
    lk = pd.read_csv(lookup, dtype=str)
    lk = lk[lk.level != "province"].copy()
    lk["lonf"], lk["latf"] = lk.lon.astype(float), lk.lat.astype(float)

    g = pd.read_csv(src, low_memory=False)
    c = g[g.country.isin(["CHN", "TWN"])].copy()
    n_all = len(c)
    c = c[c.capacity_mw >= 300].copy()
    c = c.rename(columns={"longitude": "lon", "latitude": "lat"})
    c["name_zh"] = ""
    c["capacity_mw_gppd"] = c.capacity_mw
    c["capacity_source"] = "WRI GPPD v1.3"
    c["source_url"] = SRC_GPPD
    c["status"] = ""
    c["approx"] = False
    c["data_year"] = 2021
    c["note"] = ""

    # --- 核电：中国核能行业协会 2025 年运行机组表（59 台，不含台湾地区）---
    nt = pd.read_csv(nuc, dtype=str, keep_default_na=False)
    new_rows = []
    total = 0.0
    for _, r in nt.iterrows():
        units = [float(x) for x in r.unit_capacities_mwe.split(";")]
        cap = round(sum(units), 2)
        total += cap
        base = dict(name_zh=r.plant_zh, capacity_mw=cap, primary_fuel="Nuclear", status="运行",
                    capacity_source=f"中国核能行业协会 全国核电运行情况（2025年1-12月）表3：{len(units)} 台机组额定装机合计",
                    source_url=SRC_CNEA, data_year=2025, note=r.note)
        if r.gppd_name:
            idx = c.index[(c.name == r.gppd_name) & (c.primary_fuel == "Nuclear")]
            assert len(idx) == 1, r.gppd_name
            for k, v in base.items():
                c.at[idx[0], k] = v
            continue
        if r.coord_from.startswith("gppd:"):
            gp = c[c.name == r.coord_from[5:]].iloc[0]
            lon, lat = float(gp.lon), float(gp.lat)
        else:
            s = lk[lk.name == r.coord_seat_name].iloc[0]
            lon, lat = float(s.lon), float(s.lat)
        new_rows.append(dict(name=r.plant_zh, lon=lon, lat=lat, approx=True, owner="", gppd_idnr="",
                             source="中国核能行业协会（经国家核安全局网站转载）", year_of_capacity_data=2025,
                             commissioning_year=np.nan, capacity_mw_gppd=np.nan, **base))
    assert abs(total - 62518.74) < 0.01, total  # 与协会表合计值一致
    # GPPD 里其余国内核电记录（≥300MW 且非台湾省）都应已被名单覆盖
    left = c[(c.primary_fuel == "Nuclear") & (c.country == "CHN") & (c.capacity_source == "WRI GPPD v1.3")]
    assert left.empty, left.name.tolist()

    # 台湾省核电：2025-05-17 起全部停运
    for en, zh in TW_NUC.items():
        idx = c.index[(c.name == en) & (c.primary_fuel == "Nuclear")]
        for i in idx:
            c.at[i, "name_zh"] = zh
            c.at[i, "status"] = "已停运"
            c.at[i, "note"] = "台湾省最后一台运行核电机组（核三厂2号机）2025-05-17 停机，此后台湾省无运行核电机组；装机为 GPPD 登记值"
            c.at[i, "source_url"] = SRC_GPPD + " ; 状态：" + SRC_TW

    # --- 大型水电装机与坐标：按运营方官方口径更新（GPPD 2021 年后未更新，白鹤滩坐标误用溪洛渡坝址）---
    for en, d in HYDRO_OFFICIAL.items():
        idx = c.index[(c.name == en) & (c.primary_fuel == "Hydro")]
        assert len(idx) == 1, en
        i = idx[0]
        c.at[i, "name_zh"] = d["name_zh"]
        c.at[i, "capacity_mw"] = d["capacity_mw"]
        c.at[i, "capacity_source"] = d["capacity_source"]
        c.at[i, "source_url"] = d["source_url"] + " ; 坐标与其余字段：" + SRC_GPPD
        c.at[i, "source"] = d["source"]
        c.at[i, "status"] = "运行"
        c.at[i, "data_year"] = d["data_year"]
        c.at[i, "year_of_capacity_data"] = d["data_year"]
        c.at[i, "note"] = d["note"]
        if "lonlat" in d:
            c.at[i, "lon"], c.at[i, "lat"] = d["lonlat"]
            c.at[i, "approx"] = True

    # --- 特大水电补录：乌东德（GPPD 无记录）---
    new_rows.append(dict(name="Wudongde", name_zh="乌东德水电站", capacity_mw=10200.0, primary_fuel="Hydro",
                         lon=WDD_LONLAT[0], lat=WDD_LONLAT[1], approx=True, status="运行", commissioning_year=2021,
                         capacity_source="三峡集团 2021-06-16 公告：12 台 85 万千瓦机组全部投产，总装机 1020 万千瓦",
                         source_url=SRC_WDD, source="中国长江三峡集团有限公司", owner="中国长江三峡集团有限公司",
                         gppd_idnr="", year_of_capacity_data=2021, capacity_mw_gppd=np.nan, data_year=2021,
                         note="GPPD 无记录；坝址在云南昆明禄劝县与四川凉山会东县交界（金沙江干流），坐标为坝址河段近似值（对照 rivers.geojson 金沙江干流线取点，偏差估计 ≤5km），归云南省昆明市"))
    c["country_src"] = c.country
    o = pd.concat([c, pd.DataFrame(new_rows)], ignore_index=True)

    # --- 省市归属 ---
    provs, cities, codes, hows = [], [], [], []
    for _, r in o.iterrows():
        pv, ct, cd, how = attribute(float(r.lon), float(r.lat), admin, lk)
        provs.append(pv); cities.append(ct); codes.append(cd); hows.append(how)
    o["province"], o["city"], o["city_adcode"], o["admin_method"] = provs, cities, codes, hows
    o.loc[o.country_src == "TWN", ["province", "city", "city_adcode"]] = ["台湾省", "台湾省", "710000"]
    bad = o[(o.country_src == "CHN") & (o.province == "台湾省")]
    assert bad.empty, bad.name.tolist()
    o.loc[o.name == "Wudongde", ["province", "city", "city_adcode"]] = ["云南省", "昆明市", "530100"]
    # 白鹤滩坝址跨四川宁南、云南巧家，近似坐标落在巧家一侧；沿用此前的归属（四川凉山），与官方表述“四川省宁南县和云南省巧家县”先列四川一致
    o.loc[o.name == "Baihetan Dam", ["province", "city", "city_adcode", "admin_method"]] = ["四川省", "凉山彝族自治州", "513400", "manual_cross_border"]

    # --- 标注 ---
    o["is_nuclear"] = o.primary_fuel == "Nuclear"
    o["is_nuclear_operating"] = o.is_nuclear & (o.status == "运行")
    o["is_mega_hydro"] = (o.primary_fuel == "Hydro") & (o.capacity_mw >= 5000)
    o["is_three_gorges"] = o.name.str.contains("Three Gorges", case=False)

    # --- 去重：坐标+燃料完全相同 ---
    # 只对 GPPD 原始记录去重；官方补录的同基地核电厂（秦山一/二/三期、石岛湾两座）坐标相同但是不同电厂
    key = (o.lon.round(4).astype(str) + "," + o.lat.round(4).astype(str) + "," + o.primary_fuel).where(
        o.gppd_idnr.fillna("").astype(str) != "", None)
    sizes = key.map(key.value_counts())
    grp = {k: i + 1 for i, k in enumerate(sorted(key[sizes > 1].unique()))}
    o["dup_group"] = key.map(grp).astype("Int64")
    o = o.sort_values("capacity_mw", ascending=False)
    o["count_in_totals"] = ~(o.dup_group.notna() & o.duplicated("dup_group"))
    o.loc[~o.count_in_totals, "note"] = (o.loc[~o.count_in_totals, "note"].fillna("") +
                                         "；与同组装机最大的记录坐标、燃料完全相同，疑为重复登记（也可能是同址多期），汇总时不计，同址多期时会低估").str.strip("；")
    # 人工确认的重复登记：坐标略有差异、自动去重抓不到（2026-11-30 核实）
    # 官地水电站在 GPPD 里有 Guandi（WRI1000470）和 Guadian Dam（WRI1070884）两条，各 2,400MW，实为同一座
    MANUAL_DUP = {"WRI1070884": "WRI1000470"}
    for dup_id, keep_id in MANUAL_DUP.items():
        m = o.gppd_idnr.astype(str) == dup_id
        o.loc[m, "count_in_totals"] = False
        o.loc[m, "note"] = (o.loc[m, "note"].fillna("") + f"；与 {keep_id} 为同一座电站的重复登记（官地水电站），汇总时不计").str.strip("；")

    o["data_vintage_note"] = np.where(o.capacity_source == "WRI GPPD v1.3",
                                      "WRI GPPD v1.3，最后更新 2021 年；2021 年后投产/扩容（如白鹤滩全部投产）未反映",
                                      "官方名单补录/更新")
    cols = ["name", "name_zh", "capacity_mw", "primary_fuel", "lon", "lat", "approx", "commissioning_year",
            "province", "city", "city_adcode", "admin_method", "is_nuclear", "is_nuclear_operating", "is_mega_hydro",
            "is_three_gorges", "status", "dup_group", "count_in_totals", "capacity_mw_gppd", "capacity_source",
            "owner", "gppd_idnr", "source", "source_url", "year_of_capacity_data", "data_year", "note",
            "data_vintage_note"]
    o = o[cols]
    o.to_csv(Path(out) / "power_plants.csv", index=False, encoding="utf-8")

    t = o[o.count_in_totals]
    print("GPPD 国内+台湾全部记录", n_all, "输出行", len(o), "计入汇总行", len(t), "重复组", len(grp),
          "重复行", int(o.dup_group.notna().sum()))
    print("核电", o[o.is_nuclear][["name_zh", "capacity_mw", "province", "status"]].values.tolist())
    print("运行核电装机合计", round(o[o.is_nuclear_operating].capacity_mw.sum(), 2))
    print("特大水电", o[o.is_mega_hydro][["name", "capacity_mw", "province"]].values.tolist())
    print("港澳", o[o.province.isin(["香港特别行政区", "澳门特别行政区"])][["name", "capacity_mw", "province", "count_in_totals"]].values.tolist())
    print("台湾省", int((o.province == "台湾省").sum()), "归属方法", o.admin_method.value_counts().to_dict())
    print(t.groupby("province").capacity_mw.sum().sort_values(ascending=False).head(8).round(0).to_dict())


if __name__ == "__main__":
    main(*sys.argv[1:])
