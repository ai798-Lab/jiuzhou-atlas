"""用真实清洗数据生成九州图鉴前端数据（web/data/*.json），并跑质量门槛。

用法：
  .venv/bin/python -I scripts/build_grid.py

输入：data/clean/{geo,econ,facilities,wonders}/、data/sources/*.md
输出：web/data/grid.json provinces.json cities.json wonders.json layers.json lenses.json sources.json
      data/grid_report.md（门槛报告）
首次运行会把 web/data/ 里的演示假数据备份到 web/data_mock/（已有备份则不覆盖）。
模块：grid_common（投影与工具）、grid_geo（网格与栅格聚合）、grid_econ（人口 GDP 分摊）、
      grid_entities（城市、省份、设施、奇观）、grid_meta（图层、视角、来源）。
"""
import json
import shutil
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))

from grid_common import (  # noqa: E402
    CELL_AREA, HEX_KM, ORIGIN, PROJ, REPORT, ROOT, WEB_DATA, WEB_MOCK, dump_json,
)
from grid_econ import GDP_W, POP_W, distribute, load_econ  # noqa: E402
from grid_entities import (  # noqa: E402
    FEATURE_BITS, TIER_RULE, UnitIndex, build_cities, build_facilities, build_provinces, build_wonders,
)
from grid_geo import (  # noqa: E402
    LAND_MIN_FRAC, LC_ORDER, CellLookup, aggregate_rasters, build_cells, classify_terrain, load_units, log, mark_rivers,
)
from grid_meta import build_layers, build_lenses, build_sources, check_river_names  # noqa: E402

TERRAIN_ORDER = ["plains", "hills", "mountains", "plateau", "desert", "grassland", "forest", "wetland", "snow",
                 "urban", "island", "water", "coast"]
SAR_TW = {"710000", "810000", "820000"}
OUT_FILES = ["grid", "provinces", "cities", "wonders", "layers", "lenses", "sources"]
GRID_LIMIT_MB = 6.0


def backup_mock():
    if WEB_MOCK.exists():
        return "已有 web/data_mock/，不覆盖"
    g = WEB_DATA / "grid.json"
    if not g.exists():
        return "web/data/ 无文件，跳过备份"
    with open(g, encoding="utf-8") as fh:
        head = fh.read(4000)
    if '"mock":true' not in head.replace(" ", "") and '"mock": true' not in head:
        try:
            is_mock = bool(json.loads(g.read_text(encoding="utf-8")).get("mock"))
        except Exception:
            is_mock = False
        if not is_mock:
            return "web/data/grid.json 不是演示假数据，未备份"
    WEB_MOCK.mkdir(parents=True)
    for f in sorted(WEB_DATA.glob("*.json")):
        shutil.copy2(f, WEB_MOCK / f.name)
    return f"已备份 {len(list(WEB_MOCK.glob('*.json')))} 个文件到 web/data_mock/"


def main():
    t0 = time.time()
    bk = backup_mock()
    log(bk)
    units = load_units()
    log(f"地级单元 {len(units)}")
    cells, pairs, ginfo = build_cells(units)
    lut = CellLookup(cells)
    agg = aggregate_rasters(cells, lut)
    terr, land_key = classify_terrain(cells, agg)
    river = mark_rivers(cells)
    prov_df, pref_df = load_econ()
    econ, unit_est, unit_val, erep, cell_prov = distribute(cells, pairs, units, agg, prov_df, pref_df, terr)
    cells["prov_code"] = cell_prov
    log("人口 GDP 分摊完成")
    unit_idx = UnitIndex(units)
    fbits, fac_city, fac_prov, port_tot, plog = build_facilities(cells, lut, units, unit_idx)
    wonders = build_wonders(cells, lut, unit_idx)
    for w in wonders:
        k = int(lut.at(np.array([w["cell"][0]]), np.array([w["cell"][1]]))[0])
        fbits[k] |= FEATURE_BITS["wonder"]
    cities = build_cities(cells, lut, units, pref_df, prov_df, unit_est, fac_city)
    provinces = build_provinces(units, prov_df, fac_prov, port_tot)
    layers, river_names, _ = build_layers()
    lenses = build_lenses()
    sources = build_sources()
    log("实体与图层完成")

    # ---------------------------------------------------------------- grid.json（列式）
    n = cells["n"]
    land = cells["land"]
    unit_codes = [u["adcode"] for u in units]
    owner = cells["owner"]
    cells["owner_codes"] = [unit_codes[o] if o >= 0 else "" for o in owner]
    cells["econ_pop"], cells["econ_gdp"] = econ["pop"], econ["gdp"]   # 万人、亿元
    prov_codes = sorted({u["prov"] for u in units})
    prov_ix = {c: i for i, c in enumerate(prov_codes)}
    pref_ix = {c: i for i, c in enumerate(unit_codes)}
    t_ix = {t: i for i, t in enumerate(TERRAIN_ORDER)}
    l_ix = {k: i for i, k in enumerate(LC_ORDER)}
    elev = agg["elev_mean"]
    rel = agg["elev_std"]
    col = {k: [] for k in ("q", "r", "lon", "lat", "t", "l", "e", "rel", "crop", "built", "p", "f", "pop", "gdp", "rv", "ft", "est")}
    pop_int = np.round(econ["pop"] * 10000).astype(np.int64)     # 人
    gdp_int = np.round(econ["gdp"] * 10000).astype(np.int64)     # 万元
    for i in range(n):
        col["q"].append(int(cells["q"][i]))
        col["r"].append(int(cells["r"][i]))
        col["lon"].append(int(round(cells["lon"][i] * 100)))
        col["lat"].append(int(round(cells["lat"][i] * 100)))
        col["t"].append(t_ix[terr[i]])
        lk = land_key[i]
        col["l"].append(l_ix[lk] if lk in l_ix else -1)
        col["e"].append(int(round(elev[i])) if land[i] and np.isfinite(elev[i]) else None)
        col["rel"].append(int(round(rel[i])) if land[i] and np.isfinite(rel[i]) else None)
        has = land[i] and agg["lc_total"][i] > 0
        col["crop"].append(int(round(agg["frac"]["cropland"][i] * 100)) if has else None)
        col["built"].append(round(float(agg["frac"]["urban"][i] * 100), 1) if has else None)
        if land[i]:
            col["p"].append(prov_ix[cell_prov[i]])
            col["f"].append(pref_ix[unit_codes[owner[i]]])
            col["pop"].append(int(pop_int[i]))
            col["gdp"].append(int(gdp_int[i]))
        else:
            col["p"].append(-1)
            col["f"].append(-1)
            col["pop"].append(0)
            col["gdp"].append(0)
        col["rv"].append(int(bool(river[i])))
        col["ft"].append(int(fbits[i]))
        e = (1 if econ["pop_est_share"][i] > 0.5 else 0) | (2 if econ["gdp_est_share"][i] > 0.5 else 0)
        if land[i]:
            # 格子所属地级单元本身的值是估算（统计缺）时，也置估算位
            ua = unit_codes[owner[i]]
            if (ua, "population_wan") in unit_est:
                e |= 1
            if (ua, "gdp_yi") in unit_est:
                e |= 2
        col["est"].append(e)
    grid = {
        "version": 2, "format": "columnar", "mock": False, "year": 2025,
        "hex_km": HEX_KM, "cell_area_km2": round(CELL_AREA, 3), "orientation": "pointy",
        "projection": "albers_china", "proj4": PROJ, "origin": list(ORIGIN),
        "axial_to_xy": "x = hex_km*(q + r/2)；y = hex_km*sqrt(3)/2*r（公里，y 向北）",
        "n": n,
        "dict": {"terrain": TERRAIN_ORDER, "land": LC_ORDER, "prov": prov_codes, "pref": unit_codes},
        "feature_bits": FEATURE_BITS,
        "est_bits": {"pop": 1, "gdp": 2},
        "columns": {
            "q": "轴坐标 q", "r": "轴坐标 r", "lon": "格心经度 ×100", "lat": "格心纬度 ×100",
            "t": "terrain 在 dict.terrain 中的下标", "l": "地表覆盖众数在 dict.land 中的下标（-1 缺）",
            "e": "平均海拔（米，近海格为 null）", "rel": "地势起伏：格内高程标准差（米）",
            "crop": "耕地像元占比（%）", "built": "遥感建成区像元占比（%）",
            "p": "省级单元在 dict.prov 中的下标（-1 为海）", "f": "地级单元在 dict.pref 中的下标（与格子相交面积最大者）",
            "pop": "分摊常住人口（人）", "gdp": "分摊 GDP（万元）", "rv": "有河流经过（1/0）",
            "ft": "设施位掩码，见 feature_bits", "est": "估算位掩码：1 人口、2 GDP；该项超过一半来自估算单元，或格子所属地级单元该项本身是估算时置位",
        },
        "method": {
            "land": f"格子与 DataV 地级多边形相交面积 ≥{int(LAND_MIN_FRAC * 100)}% 为陆地格；面积 ≥1 平方公里的岛屿和 21°N 以南的全部岛礁所在格也保留；每个地级单元至少拥有 1 格",
            "sea": "陆地外两圈为近海（第 1 圈 coast，第 2 圈 water）",
            "pref": "格子与地级多边形相交面积最大者",
            "pref_caveat": "格子的人口、GDP 按所有相交地级单元分摊后合计，可能含相邻城市分摊的部分；按 f 归属把格子加总不等于该市统计值（城市面板直接用统计值，不加总格子）。逐市偏差分布见 data/grid_report.md",
            "elevation": "CGIAR-CSI SRTM 90m v4.1 先平均到 1/60°，再按格求均值与标准差；原始栅格不随网页发布（courtesy of CIAT）",
            "landcover": "GLAD 2020 按 0.01° 点采样，按格统计各类像元占比与众数",
            "allocation": "地级值 × 相交面积 × 土地权重；缺数据单元按省残差估算；最后按省总量校准",
            "pop_weights": POP_W, "gdp_weights": GDP_W,
        },
        "cols": col,
    }

    # ---------------------------------------------------------------- 门槛
    gates, problems = [], []

    def gate(name, ok, detail):
        gates.append((name, bool(ok), detail))
        if not ok:
            problems.append(f"{name}：{detail}")

    prov_tot = {r.adcode: r for r in prov_df.itertuples()}
    land_prov = np.array([cell_prov[i] if land[i] else "" for i in range(n)])
    per = {}
    for key, colname in (("pop", "population_wan"), ("gdp", "gdp_yi")):
        cs = {p: float(np.sum(np.array(col[key])[land_prov == p])) / 10000 for p in prov_codes}
        per[key] = cs
        main31 = [p for p in prov_codes if p not in SAR_TW]
        tot_cells = sum(cs[p] for p in main31)
        tot_csv = sum(float(getattr(prov_tot[p], colname)) for p in main31)
        err = tot_cells / tot_csv - 1
        gate(f"31 省区市{'人口' if key == 'pop' else 'GDP'}格子合计误差 <1%", abs(err) < 0.01,
             f"格子 {tot_cells:,.2f} vs provinces.csv {tot_csv:,.2f}，误差 {err * 100:+.4f}%")
        worst = max(main31, key=lambda p: abs(cs[p] / float(getattr(prov_tot[p], colname)) - 1))
        werr = cs[worst] / float(getattr(prov_tot[worst], colname)) - 1
        gate(f"每省{'人口' if key == 'pop' else 'GDP'}格子合计误差 <1%（31 省）", abs(werr) < 0.01,
             f"最大误差 {prov_tot[worst].name} {werr * 100:+.4f}%")
        for p in sorted(SAR_TW):
            e2 = cs[p] / float(getattr(prov_tot[p], colname)) - 1
            gate(f"{prov_tot[p].name}{'人口' if key == 'pop' else 'GDP'}格子合计误差 <1%（单独报告）", abs(e2) < 0.01,
                 f"格子 {cs[p]:,.2f} vs {float(getattr(prov_tot[p], colname)):,.2f}，误差 {e2 * 100:+.4f}%")
    land_idx = np.where(land)[0]
    no_terr = [i for i in land_idx if terr[i] not in TERRAIN_ORDER or terr[i] == "coast"]
    gate("所有陆地格都有 terrain", not no_terr, f"缺 terrain 的陆地格 {len(no_terr)}")
    no_prov = [i for i in land_idx if not cell_prov[i]]
    gate("所有陆地格都有 prov", not no_prov, f"缺 prov 的陆地格 {len(no_prov)}")
    no_pref = [i for i in land_idx if owner[i] < 0]
    gate("没有 pref 的陆地格数（列出）", True, f"{len(no_pref)} 个")
    bad_rivers = check_river_names(river_names)
    gate("河流名无境外河名、无繁体字", not bad_rivers, f"问题 {bad_rivers}" if bad_rivers else f"检查 {len(river_names)} 个有名河段，0 命中")
    tifs = [str(p.relative_to(ROOT)) for p in (ROOT / "web").rglob("*") if p.suffix.lower() in (".tif", ".tiff")]
    gate("web/ 下没有 .tif 文件", not tifs, f"发现 {tifs}" if tifs else "0 个")
    owned_units = set(owner[land].tolist())
    gate("每个地级单元至少 1 个陆地格", len(owned_units) == len(units), f"{len(owned_units)}/{len(units)}")
    owned_prov = {cell_prov[i] for i in land_idx}
    gate("34 个省级单元都有格子（含台湾省、香港、澳门）", len(owned_prov) == 34, f"{len(owned_prov)} 个")
    nanhai = [i for i in land_idx if cells["lat"][i] < 21.0 and cell_prov[i] in ("460000", "440000")]
    gate("南海诸岛有陆地格", len(nanhai) > 0, f"21°N 以南的海南/广东陆地格 {len(nanhai)} 个")
    gate("视角 ≥15 个", len(lenses) >= 15, f"{len(lenses)} 个")
    # 扫描范围：视角、省、市、奇观、来源（sources.json 会显示在来源弹窗里），加上前端 web/js/*.js 与 web/index.html
    txt = json.dumps([lenses, provinces, cities, wonders, sources], ensure_ascii=False)
    for fp in sorted((ROOT / "web" / "js").rglob("*.js")) + [ROOT / "web" / "index.html"]:
        txt += "\n" + fp.read_text(encoding="utf-8")
    # 世界遗产官方中文名（如“中国大运河”）是专名，先剔除再查
    for w in wonders:
        if w["type"] == "world_heritage":
            txt = txt.replace(w["name"], "")
    # 来源文件标题里的政策专名（如国务院新闻稿标题“开创美丽中国建设新局面”）
    for proper in ("美丽中国",):
        txt = txt.replace(proper, "")
    # “中国”只允许出现在机构/专名里（如中国核能行业协会、中国人民大学、中国丹霞、中国政府网）
    import re
    allowed = re.compile(r"中国(核能行业协会|人民大学|科学技术大学|农业大学|丹霞|政府网|南方|日报|统计年鉴|传媒|石油|地质|矿业|药科|海洋|民航|美术学院|音乐学院|戏曲学院|政法|社会科学|计量|刑事|劳动关系|青年|消防|民用航空|人民警察|科学院|医科|经济网|新闻网|采招网|南水北调集团|长江三峡集团|长江电力|铁路总公司|网)")
    stray = [m.group(0) for m in re.finditer(r"中国.{0,8}", txt) if not allowed.match(m.group(0))]
    gate("视角、省、市、奇观、来源文案与 web/js、index.html 无“中国”地名称呼", not stray, f"命中 {sorted(set(stray))[:10]}" if stray else "0 命中（机构与校名等专名除外）")

    # ---------------------------------------------------------------- 写出
    sizes = {}
    sizes["grid"] = dump_json(WEB_DATA / "grid.json", grid)
    sizes["provinces"] = dump_json(WEB_DATA / "provinces.json", provinces)
    sizes["cities"] = dump_json(WEB_DATA / "cities.json", cities)
    sizes["wonders"] = dump_json(WEB_DATA / "wonders.json", wonders)
    sizes["layers"] = dump_json(WEB_DATA / "layers.json", layers)
    sizes["lenses"] = dump_json(WEB_DATA / "lenses.json", lenses, compact=False)
    sizes["sources"] = dump_json(WEB_DATA / "sources.json", sources)
    gate(f"grid.json < {GRID_LIMIT_MB:g}MB", sizes["grid"] < GRID_LIMIT_MB * 1e6, f"{sizes['grid'] / 1e6:.2f}MB")

    # ---------------------------------------------------------------- 报告
    write_report(gates, sizes, cells, terr, erep, unit_est, ginfo, plog, wonders, cities, provinces, per, prov_tot,
                 layers, lenses, sources, no_pref, bk, time.time() - t0)
    log(f"完成，用时 {time.time() - t0:.1f}s")
    for g in gates:
        print(("PASS " if g[1] else "FAIL ") + g[0] + " · " + g[2])
    if problems:
        raise SystemExit("门槛未通过：\n" + "\n".join(problems))


def write_report(gates, sizes, cells, terr, erep, unit_est, ginfo, plog, wonders, cities, provinces, per, prov_tot,
                 layers, lenses, sources, no_pref, bk, secs):
    import collections
    land = cells["land"]
    L = []
    L.append("# 九州图鉴网格数据门槛报告")
    L.append("")
    L.append(f"生成脚本：scripts/build_grid.py。{bk}。")
    L.append("")
    L.append("## 一、门槛")
    L.append("")
    L.append("| 结果 | 门槛 | 实测 |")
    L.append("|---|---|---|")
    for name, ok, d in gates:
        L.append(f"| {'PASS' if ok else 'FAIL'} | {name} | {d} |")
    L.append("")
    L.append("## 二、输出文件")
    L.append("")
    L.append("| 文件 | 体积 |")
    L.append("|---|---|")
    for k, v in sizes.items():
        L.append(f"| web/data/{k}.json | {v / 1e6:.3f} MB |")
    L.append("")
    L.append("## 三、网格")
    L.append("")
    L.append(f"- 格子 {cells['n']} 个：陆地 {int(land.sum())}，近海 {int((~land).sum())}；候选 {ginfo['candidates']}。")
    L.append(f"- 岛礁规则保留的陆地格 {ginfo['island_cells']} 个；强制归属（单元太小、没有自己的格）：{ginfo['forced']}。")
    L.append(f"- 没有 pref 的陆地格：{len(no_pref)} 个。")
    c = collections.Counter(terr[land])
    L.append("- 陆地格地形：" + "、".join(f"{k} {v}" for k, v in c.most_common()))
    L.append(f"- 图层点数：{layers['meta']['points']}；简化容差（公里）：{layers['meta']['simplify_tolerance_km']}。")
    L.append("")
    L.append("## 四、人口与 GDP 分摊（逐省）")
    L.append("")
    L.append("单位：人口万人、GDP 亿元。“单元合计”= 已知地级 + 估算；校准系数 = 省总量 ÷ 单元合计（全部格子统一乘以该系数）。")
    L.append("")
    for key, label in (("pop", "人口"), ("gdp", "GDP")):
        L.append(f"### {label}")
        L.append("")
        L.append("| 省级单元 | 省总量 | 已知地级合计 | 缺数据单元 | 估算方法 | 单元合计 | 校准系数 | 格子合计 | 误差 |")
        L.append("|---|---|---|---|---|---|---|---|---|")
        for p, r in erep[key].items():
            nm = prov_tot[p].name
            cs = per[key][p]
            L.append(f"| {nm} | {r['total']:,.2f} | {r['known_sum']:,.2f} | {'、'.join(r['missing']) or '—'} | "
                     f"{r['method'] or '—'} | {r['units_sum']:,.2f} | {r['calib']:.4f} | {cs:,.2f} | "
                     f"{(cs / r['total'] - 1) * 100:+.4f}% |")
        L.append("")
    L.append("## 五、估算的单元")
    L.append("")
    L.append("以下单元的值不是统计数字，是按方法估算后分摊到格子的；cities.json 里 stats 仍为空（前端显示“缺”），估算值放在 estimates 字段。")
    L.append("")
    L.append("| 单元 | 字段 | 估算值 | 方法 |")
    L.append("|---|---|---|---|")
    name_of = {c["adcode"]: c["name"] for c in cities}
    for (a, colname), e in sorted(unit_est.items()):
        L.append(f"| {name_of.get(a, a)}（{a}） | {colname} | {e['value']:,.2f} | {e['method']} |")
    L.append("")
    L.append("## 五b、地级格子合计偏差分布（如实报告，不设门槛）")
    L.append("")
    L.append("把每个陆地格按 f（相交面积最大的地级单元）整格归属后加总，与该单元统计值（缺则用估算值）比较。格子数值含相邻城市分摊，所以小单元、边界长的单元偏差大；城市面板直接用统计值，不受影响。要按市加总须改用多市分摊明细。")
    L.append("")
    owner_codes = cells["owner_codes"]
    ref = {}
    for cc in cities:
        for colname in ("population_wan", "gdp_yi"):
            v = (cc.get("stats") or {}).get(colname)
            if v is None and cc.get("estimates") and colname in cc["estimates"]:
                v = cc["estimates"][colname]["value"]
            ref[(cc["adcode"], colname)] = v
    for key, colname, label in (("pop", "population_wan", "人口"), ("gdp", "gdp_yi", "GDP")):
        sums = collections.defaultdict(float)
        for i in np.where(land)[0]:
            sums[owner_codes[i]] += float(cells["econ_" + key][i])
        devs = []
        for cc in cities:
            rv = ref.get((cc["adcode"], colname))
            if rv:
                devs.append((cc["name"], (sums[cc["adcode"]] / rv - 1) * 100))
        ab = np.abs([d for _, d in devs])
        bins = [(0, 5), (5, 10), (10, 20), (20, 40), (40, float("inf"))]
        dist = "、".join(f"{'≤' if lo == 0 else '>' + str(lo) + '% 且 ≤'}{hi:g}%：{int(((ab > lo) & (ab <= hi)).sum()) if lo else int((ab <= hi).sum())}"
                         if hi != float("inf") else f">{lo}%：{int((ab > lo).sum())}" for lo, hi in bins)
        L.append(f"- {label}（{len(devs)} 个有值单元）：中位数绝对偏差 {np.median(ab):.1f}%；{dist}。")
        worst = sorted(devs, key=lambda x: -abs(x[1]))[:12]
        L.append(f"  - 偏差最大的 12 个：" + "、".join(f"{n} {d:+.0f}%" for n, d in worst))
    L.append("")
    L.append("## 六、设施与奇观")
    L.append("")
    tcount = collections.Counter(w["type"] for w in wonders)
    L.append(f"- 奇观 {len(wonders)} 个：" + "、".join(f"{k} {v}" for k, v in tcount.items())
             + f"；画图标 {sum(w['icon'] for w in wonders)} 个，同格不画图标 {sum(not w['icon'] for w in wonders)} 个；approx=true {sum(w['approx'] for w in wonders)} 个。")
    L.append(f"- 不画点、只进汇总的设施行 {len(plog['not_drawn'])} 条：{'、'.join(plog['not_drawn'])}。")
    L.append(f"- 没落进任何陆地格的设施：{plog['unplaced'] or '无'}。")
    tc = collections.Counter(c["tier"] for c in cities)
    L.append(f"- 城市 {len(cities)} 个，分级：{dict(tc)}。分级规则：{TIER_RULE}")
    ds = collections.Counter(c["data_status"] for c in cities)
    L.append(f"- 城市数据状态：{dict(ds)}。")
    L.append(f"- 视角 {len(lenses)} 个：{'、'.join(l['name'] for l in lenses)}。")
    L.append(f"- 来源条目 {len(sources)} 条。")
    L.append("")
    REPORT.write_text("\n".join(L) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
